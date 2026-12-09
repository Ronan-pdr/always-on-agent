"""Reasoning trace: what the agent did, step by step, for the dashboard.

Rules: tool and guardrail summaries are computed from real outputs (deterministic, never written by
a model); `thought` steps carry only text the model actually returned. Nothing is invented.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from . import tools as T
from .grounding import is_grounded
from .loader import Repo, ts

TRIAGE_TOOLS = ("list_issues", "read_file", "deploys_near", "match_stack_to_deploys", "match_runbooks",
                "get_timeline", "submit_triage")
CONTRACT_RULES_TOOL = "contract_rules"  # the heuristic compliance checker
KNOWN_TOOLS = frozenset(TRIAGE_TOOLS) | {CONTRACT_RULES_TOOL}


class Tracer:
    def __init__(self, source: str, timed: bool = True):
        self.source, self.steps, self._timed = source, [], timed
        self._t0, self._lock = time.monotonic(), threading.Lock()

    def add(self, kind: str, title: str, *, tool: str | None = None, input: dict | None = None,
            output_summary: str | None = None, issue_ids: list[str] | None = None, contract: str | None = None,
            status: str | None = None, text: str | None = None) -> None:
        with self._lock:
            self.steps.append({
                "n": len(self.steps) + 1, "kind": kind, "title": title, "tool": tool, "input": input or {},
                "output_summary": output_summary, "issue_ids": issue_ids or [], "contract": contract,
                "status": status, "text": text,
                "t_ms": round((time.monotonic() - self._t0) * 1000) if self._timed else None,
            })

    def to_dict(self) -> dict:
        return {"source": self.source, "steps": self.steps}


def record_tool(tracer: Tracer, handlers: dict, name: str, args: dict):
    """Run a tool, record it with a deterministic summary, return its output (exceptions propagate)."""
    try:
        out = handlers[name](**args)
    except Exception as exc:
        tracer.add("tool", _title(name, args), tool=name, input=args, output_summary=f"error: {exc}",
                   issue_ids=_ids(args), status="rejected")
        raise
    tracer.add("tool", _title(name, args), tool=name, input=args, output_summary=summarize(name, args, out),
               issue_ids=_ids(args) or _ids_in(name, out), status="ok")
    return out


def _ids(args: dict) -> list[str]:
    if "issue_id" in args:
        return [args["issue_id"]]
    path = args.get("path", "")
    return [Path(path).stem] if path.startswith("issues/") else []


def _ids_in(name: str, out) -> list[str]:
    return [i["id"] for i in out] if name == "list_issues" else []


def _title(name: str, args: dict) -> str:
    iid = args.get("issue_id")
    return {
        "list_issues": "Lists the open issues",
        "get_timeline": "Builds the timeline of issues, symptom onsets and deploys",
        "read_file": f"Reads {args.get('path')}",
        "deploys_near": f"Looks for deploys in the {args.get('hours_before', 6):g}h before {iid}'s onset",
        "match_stack_to_deploys": f"Matches {iid}'s stack-trace frames to deployed files",
        "match_runbooks": f"Ranks runbooks against {iid}'s symptoms",
    }.get(name, name)


def summarize(name: str, args: dict, out) -> str:
    if name == "list_issues":
        dl = [f"{i['id']} has a deadline at {i['deadline']['at'][11:16]} UTC" for i in out if i["deadline"]]
        return f"{len(out)} open issues: {', '.join(i['id'] for i in out)}" + (f"; {dl[0]}" if dl else "")
    if name == "get_timeline":
        kinds = {k: sum(e["kind"] == k for e in out) for k in ("issue", "deploy", "signal")}
        return (f"{len(out)} events, {out[0]['at'][:10]} to {out[-1]['at'][:10]}: {kinds['issue']} issues, "
                f"{kinds['deploy']} deploys, {kinds['signal']} reported symptom onsets") if out else "no events"
    if name == "read_file":
        path = args["path"]
        if path.startswith("issues/"):
            issue = json.loads(out)
            return f"\"{issue['title']}\", opened {issue['opened_at'][:16].replace('T', ' ')}"
        if path.startswith("deploys/"):
            ds = json.loads(out)["deploys"]
            return f"{len(ds)} deploys: " + ", ".join(f"{d['service']} {d['version']}" for d in ds)
        return f"{out.splitlines()[0].lstrip('# ')} ({len(out.splitlines())} lines)"
    if name == "deploys_near":
        parts = []
        for d in out["deploys"]:
            ref = d["ref"].replace("@", " ")
            if d["position"] == "before_onset":
                parts.append(f"{ref}, {d['delta_minutes']} min before onset")
            elif d["position"] == "between_onset_and_report":
                parts.append(f"{ref}, after onset but before the report (partial match)")
            else:
                parts.append(f"{ref}, AFTER the report: ruled out")
        onset = f"onset {out['onset'][:16].replace('T', ' ')}" + (f" ('{out['onset_evidence']}')" if out["onset_evidence"] else "")
        return f"{onset}: " + ("; ".join(parts) if parts else "no deploys in the window")
    if name == "match_stack_to_deploys":
        if not out["frames"]:
            return "no stack trace in the issue"
        hits = "; ".join(f"{m['ref'].replace('@', ' ')} changed {', '.join(m['matching_files'])}" for m in out["matches"])
        return f"frames {', '.join(out['frames'])}: " + (hits or "no deploy touched these files")
    if name == "match_runbooks":
        r = out["ranked"]
        best = f"best {r[0]['path']} (score {r[0]['score']}: {', '.join(r[0]['matched_terms'][:5])})"
        return best + (f"; next {r[1]['path']} ({r[1]['score']})" if len(r) > 1 else "") if r[0]["score"] else "no runbook matches"
    return ""


# ---------------------------------------------------------------- guardrails (recomputable on any report)

def guardrail_steps(tracer: Tracer, repo: Repo, incidents: list[dict]) -> None:
    quotes = [(i["id"], e) for i in incidents for e in i["evidence"]]
    bad = [f"{iid}: {e['source']}" for iid, e in quotes if not is_grounded(e["quote"], repo.source_text(e["source"]))]
    tracer.add("guardrail", f"Verifies {len(quotes)} evidence quotes appear verbatim in their sources",
               output_summary=f"{len(quotes) - len(bad)}/{len(quotes)} found verbatim"
               + (f"; not found: {', '.join(bad)}" if bad else ""),
               issue_ids=sorted({i["id"] for i in incidents}), status="rejected" if bad else "ok")

    causes = [(i["id"], i["suspected_cause"]["deploy"]) for i in incidents
              if i.get("suspected_cause") and i["suspected_cause"].get("deploy")]
    late = []
    for iid, d in causes:
        real = repo.deploy(f"{d['service']}@{d['version']}")
        if not real or (iid in repo.issues and ts(real["deployed_at"]) > ts(repo.issues[iid]["opened_at"])):
            late.append(f"{iid} -> {d['service']} {d['version']}")
    tracer.add("guardrail", "Checks every suspected deploy exists and shipped before its issue was opened",
               output_summary=f"{len(causes)} suspected deploys, " + (f"invalid: {', '.join(late)}" if late else
                                                                       "all real and causally ordered"),
               issue_ids=[iid for iid, _ in causes], status="rejected" if late else "ok")

    by_id = {i["id"]: i for i in incidents}
    asym = [f"{i['id']}->{o}" for i in incidents for o in i["linked_to"] if i["id"] not in by_id.get(o, {}).get("linked_to", [])]
    sev = [i["id"] for i in incidents if (i["classification"] == "not_incident") != (i["severity"] is None)]
    pairs = sorted({tuple(sorted((i["id"], o))) for i in incidents for o in i["linked_to"]})
    tracer.add("guardrail", "Checks incident links are mutual and non-incidents carry no severity",
               output_summary=(f"links: {', '.join(a + '<->' + b for a, b in pairs) or 'none'}"
                               + (f"; one-way: {', '.join(asym)}" if asym else "")
                               + (f"; severity/classification mismatch: {', '.join(sev)}" if sev else "")),
               issue_ids=sorted({x for p in pairs for x in p}), status="rejected" if asym or sev else "ok")


def compliance_quote_step(tracer: Tracer, repo: Repo, review: dict) -> None:
    text = repo.contracts.get(review["contract"])
    bad = [f["rule"] for f in review["findings"] if not is_grounded(f["quote"], text)]
    n = len(review["findings"])
    tracer.add("guardrail", f"Verifies {n} quotes appear verbatim in {review['contract']}",
               output_summary=f"{n - len(bad)}/{n} found verbatim" + (f"; not found: {', '.join(bad)}" if bad else ""),
               contract=review["contract"], status="rejected" if bad else "ok")


def findings_summary(findings: list[dict]) -> str:
    count = {s: sum(f["status"] == s for f in findings) for s in ("violation", "warning", "ok")}
    v = [f["rule"] for f in findings if f["status"] == "violation"]
    return (f"{count['violation']} violations, {count['warning']} warnings, {count['ok']} ok"
            + (f" (violations: {', '.join(v)})" if v else ""))


# ---------------------------------------------------------------- heuristic mode

def heuristic_triage_steps(tracer: Tracer, repo: Repo, incidents: list[dict], headline: str) -> None:
    """The deterministic tool calls the heuristic relies on, replayed for the record, then its guardrails."""
    h = T.handlers(repo)
    record_tool(tracer, h, "list_issues", {})
    record_tool(tracer, h, "get_timeline", {})
    for iid in repo.issues:
        record_tool(tracer, h, "deploys_near", {"issue_id": iid})
        record_tool(tracer, h, "match_stack_to_deploys", {"issue_id": iid})
        record_tool(tracer, h, "match_runbooks", {"issue_id": iid})
    tracer.add("submit", "Assembles the triage with explicit rules (no LLM)",
               output_summary=headline, issue_ids=[i["id"] for i in incidents], status="ok")
    guardrail_steps(tracer, repo, incidents)

