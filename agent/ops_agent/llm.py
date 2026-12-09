"""LLM triage: Claude Opus 5.5 drives the deterministic tools, then submits a schema-checked report.

The loop is a plain manual tool-use loop (no hidden framework) so every guardrail is visible:
  * tools return facts only; the model supplies judgment (cause, severity, links, ruled-out);
  * `submit_triage` is validated in code: schema, coverage, causality, link symmetry and
    evidence grounding. Rejections go back as tool errors so the model repairs its own output;
  * after MAX_SUBMISSIONS failures we raise and the caller falls back to the heuristic.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from pydantic import ValidationError

from . import tools as T
from .grounding import is_grounded
from .loader import Repo, deploy_ref, ts
from .schema import Incident, Model
from .trace import Tracer, guardrail_steps, record_tool

MAX_TURNS = 24
MAX_SUBMISSIONS = 3
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM = """You are the on-call triage agent for a production engineering team. You read open issues,
correlate them with deploys and runbooks, and hand the human on-call a report they can act on in minutes.

How to work
- Facts come from tools: use them for every timestamp, delta and file match rather than computing yourself.
  Read the issue, deploy and runbook text you rely on with read_file.
- Judge causality carefully. A deploy AFTER an issue was opened cannot have caused it: list it in ruled_out.
  If symptoms began before the suspect deploy, the match is partial: say so and keep confidence medium (0.5-0.7).
- Look across issues: two issues can share one root cause (e.g. a code bug plus a config/flag change that
  exposed more users to it). Link them both ways in linked_to and give them the same cluster.
- Something that is not broken (feature request, question) is classification "not_incident", severity null.
- Severity: P0 broad customer impact on a critical path; P1 one tenant or partial critical impact; P2 degraded
  or intermittent; P3 cosmetic or single user. Follow a matched runbook's severity guide when it has one.
- Every incident needs evidence: quotes copied VERBATIM from the cited file (fragments may be joined with
  " ... "). source is a repo path; deploys use "deploys/recent.json#<service>@<version>". Quotes are
  machine-checked; an unverifiable quote rejects the whole submission.
- ruled_out: the tempting wrong explanations and the evidence against each. do_not: actions that would
  make things worse (from runbooks or the evidence).
- recommended_actions: concrete, owned, with risk. Anything that changes production (rollback, flag flip,
  config change, redeploy) has requires_human=true. You only propose; humans execute.
- Prefer the fastest, narrowest mitigation, and note any deadline mentioned in an issue.

When done, call submit_triage once with one entry per open issue and a one-sentence headline for on-call."""


class Submission(Model):
    headline: str
    incidents: list[Incident]


def _tool(name: str, description: str, properties: dict | None = None, required: list[str] | None = None) -> dict:
    return {"name": name, "description": description, "eager_input_streaming": True,
            "input_schema": {"type": "object", "properties": properties or {}, "required": required or [],
                             "additionalProperties": False}}


_ISSUE = {"issue_id": {"type": "string", "description": "e.g. PROD-4521"}}
TOOLS = [
    _tool("list_issues", "All open issues: id, title, opened_at, symptom onset and any deadline."),
    _tool("read_file", "Read a data file: issues/<id>.json, deploys/recent.json, runbooks/<name>.md.",
          {"path": {"type": "string"}}, ["path"]),
    _tool("deploys_near", "Deploys around an issue with minutes-before-onset and causal position "
          "(before_onset | between_onset_and_report | after_report). after_report deploys are ruled out.",
          _ISSUE | {"hours_before": {"type": "number", "description": "look-back from onset, default 6"}}, ["issue_id"]),
    _tool("match_stack_to_deploys", "Stack-trace frames in an issue and deploys whose files_changed contain them.",
          _ISSUE, ["issue_id"]),
    _tool("match_runbooks", "Runbooks ranked by symptom overlap with an issue.", _ISSUE, ["issue_id"]),
    _tool("get_timeline", "Chronological issues, symptom onsets and deploys."),
    {**_tool("submit_triage", "Submit the final triage. Validated in code; errors are returned for you to fix."),
     "input_schema": Submission.model_json_schema()},
]


def run_triage(repo: Repo, client, model: str, as_of: str, tracer: Tracer | None = None,
               log: Callable[[str], None] = print) -> tuple[list[dict], str, int]:
    """Returns (incidents, headline, tool_calls). Raises if no valid submission is produced."""
    tracer = tracer or Tracer("live")
    handlers = T.handlers(repo)
    messages: list[dict] = [{"role": "user", "content":
                             f"It is {as_of}. Triage every open issue in this repository, then call submit_triage."}]
    tool_calls = submissions = 0
    for _ in range(MAX_TURNS):
        with client.beta.messages.stream(
            model=model, max_tokens=64000, system=SYSTEM, tools=TOOLS, messages=messages,
            thinking={"type": "adaptive", "display": "summarized"}, output_config={"effort": "high"},
            cache_control={"type": "ephemeral"}, betas=[FALLBACK_BETA], fallbacks="default",
        ) as stream:
            response = stream.get_final_message()
        if response.stop_reason in ("refusal", "max_tokens"):
            raise RuntimeError(f"triage stopped: {response.stop_reason}")
        messages.append({"role": "assistant", "content": response.content})
        _record_thoughts(tracer, response.content)
        uses = [b for b in response.content if b.type == "tool_use"]
        if not uses:
            messages.append({"role": "user", "content": "Call submit_triage with your final report."})
            continue
        results = []
        for use in uses:
            tool_calls += 1
            if use.name == "submit_triage":
                submissions += 1
                parsed, problems = validate_submission(repo, use.input)
                log(f"  submit_triage #{submissions}: " + ("ok" if not problems else f"{len(problems)} problem(s)"))
                tracer.add("submit", f"Submits the triage (attempt {submissions})",
                           output_summary=parsed.get("headline") if not problems else f"{len(problems)} problem(s)",
                           issue_ids=[i["id"] for i in parsed.get("incidents", [])],
                           status="rejected" if problems else "ok", text="\n".join(problems) or None)
                if parsed:
                    guardrail_steps(tracer, repo, parsed["incidents"])
                if not problems:
                    return parsed["incidents"], parsed["headline"], tool_calls
                if submissions >= MAX_SUBMISSIONS:
                    raise ValueError("triage failed validation: " + "; ".join(problems[:5]))
                results.append(_result(use.id, "Rejected. Fix and resubmit:\n- " + "\n- ".join(problems), True))
                continue
            log(f"  tool {use.name}({json.dumps(use.input)})")
            try:
                out = record_tool(tracer, handlers, use.name, dict(use.input))
                results.append(_result(use.id, out if isinstance(out, str) else json.dumps(out, indent=1)))
            except (KeyError, TypeError, ValueError, OSError) as exc:
                results.append(_result(use.id, f"Error: {exc}", True))
        messages.append({"role": "user", "content": results})
    raise RuntimeError(f"no valid submission after {MAX_TURNS} turns")


def _record_thoughts(tracer: Tracer, content) -> None:
    """Only what the model actually returned: visible text and summarized thinking."""
    for block in content:
        if block.type == "text" and block.text.strip():
            tracer.add("thought", "Model says", text=block.text.strip())
        elif block.type == "thinking" and getattr(block, "thinking", "").strip():
            tracer.add("thought", "Model reasoning (summary)", text=block.thinking.strip())


def _result(tool_use_id: str, content: str, is_error: bool = False) -> dict:
    return {"type": "tool_result", "tool_use_id": tool_use_id, "content": content, "is_error": is_error}


def validate_submission(repo: Repo, raw: dict) -> tuple[dict, list[str]]:
    """Schema + semantic guardrails. Returns (parsed, problems); problems == [] means accept."""
    try:
        sub = Submission.model_validate(raw).model_dump()
    except ValidationError as exc:
        return {}, [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:10]]
    problems = []
    ids = [i["id"] for i in sub["incidents"]]
    if sorted(ids) != sorted(repo.issues):
        problems.append(f"need exactly one entry per open issue {sorted(repo.issues)}, got {ids}")
    by_id = {i["id"]: i for i in sub["incidents"]}
    for inc in sub["incidents"]:
        iid = inc["id"]
        if (inc["classification"] == "not_incident") != (inc["severity"] is None):
            problems.append(f"{iid}: severity must be null exactly when classification is not_incident")
        for other in inc["linked_to"]:
            if iid not in by_id.get(other, {}).get("linked_to", []):
                problems.append(f"{iid}: linked_to {other} must be symmetric (and {other} must exist)")
        cause = (inc["suspected_cause"] or {}).get("deploy")
        if cause:
            real = repo.deploy(f"{cause['service']}@{cause['version']}")
            if not real:
                problems.append(f"{iid}: suspected deploy {cause['service']}@{cause['version']} does not exist")
            elif iid in repo.issues and ts(real["deployed_at"]) > ts(repo.issues[iid]["opened_at"]):
                problems.append(f"{iid}: {deploy_ref(real)} was deployed after the issue was opened; it cannot be the cause")
            elif any(cause[k] != real[k] for k in cause):
                problems.append(f"{iid}: suspected deploy fields must match deploys/recent.json exactly")
        for ev in inc["evidence"]:
            if not is_grounded(ev["quote"], repo.source_text(ev["source"])):
                problems.append(f"{iid}: quote not found verbatim in {ev['source']}: {ev['quote']!r}")
    return sub, problems
