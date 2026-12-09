"""Backfill a `trace` onto a report from an LLM run that predates tracing.

    python -m agent.ops_agent.backfill_trace [report.json ...]   # default: ops/latest.json

The tool calls the live run logged (in order) are re-executed against tools.py to get their real
outputs; trace.source = "replayed". There are no thought steps: we did not record the model's
text, and we do not invent it. Guardrails are recomputed on the stored report. No other field changes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import tools as T
from .loader import Repo
from .trace import Tracer, compliance_quote_step, findings_summary, guardrail_steps, record_tool

ROOT = Path(__file__).resolve().parents[2]
RUN_ID = "run-2026-12-09T13-47-37Z"
ISSUES = ["PROD-4487", "PROD-4498", "PROD-4506", "PROD-4519", "PROD-4521"]

# The tool-call log of RUN_ID, in order (submit_triage #1 was accepted).
CALLS: list[tuple[str, dict]] = [
    ("list_issues", {}), ("get_timeline", {}),
    *[("read_file", {"path": f"issues/{i}.json"}) for i in ISSUES],
    ("read_file", {"path": "deploys/recent.json"}),
    ("deploys_near", {"issue_id": "PROD-4487", "hours_before": 24}),
    ("deploys_near", {"issue_id": "PROD-4498"}),
    ("deploys_near", {"issue_id": "PROD-4519", "hours_before": 72}),
    ("deploys_near", {"issue_id": "PROD-4521"}),
    ("match_stack_to_deploys", {"issue_id": "PROD-4521"}),
    ("match_stack_to_deploys", {"issue_id": "PROD-4487"}),
    *[("match_runbooks", {"issue_id": i}) for i in ["PROD-4487", "PROD-4498", "PROD-4519", "PROD-4521", "PROD-4506"]],
    *[("read_file", {"path": f"runbooks/{r}.md"}) for r in
      ["payment-service-degraded", "auth-502-windows", "cdn-upload-latency"]],
]


def replay(report: dict, repo: Repo) -> dict:
    tracer = Tracer("replayed", timed=False)
    handlers = T.handlers(repo)
    for name, args in CALLS:
        record_tool(tracer, handlers, name, args)
    tracer.add("submit", "Submits the triage (attempt 1)", output_summary=report["summary"]["headline"],
               issue_ids=[i["id"] for i in report["incidents"]], status="ok")
    guardrail_steps(tracer, repo, report["incidents"])
    model = report["run"]["models"]["extraction"]
    for review in report["compliance"]:
        tracer.add("model_call", f"{model} reviews {review['contract']} against the 7 policy rules",
                   contract=review["contract"], output_summary=findings_summary(review["findings"]), status="ok")
        compliance_quote_step(tracer, repo, review)
    return tracer.to_dict()


def main(paths: list[str]) -> int:
    repo = Repo.load(ROOT)
    for path in [Path(p) for p in paths] or [ROOT / "ops/latest.json"]:
        report = json.loads(path.read_text())
        if report["run"]["id"] != RUN_ID:
            print(f"skip {path}: run {report['run']['id']} is not {RUN_ID}")
            continue
        before = {k: v for k, v in report.items() if k != "trace"}
        report["trace"] = replay(report, repo)
        assert {k: v for k, v in report.items() if k != "trace"} == before
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(f"{path}: trace with {len(report['trace']['steps'])} replayed steps")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
