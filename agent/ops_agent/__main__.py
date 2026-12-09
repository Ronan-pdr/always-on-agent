"""CLI: python -m agent.ops_agent [--promote] [--act] [--gh] [--out PATH] [--heuristic]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals.run import evaluate, scorecard

from .agent import run
from .report import briefing

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m agent.ops_agent", description="Always-on ops agent: one triage run.")
    p.add_argument("--act", action="store_true", help="write triage annotations into issues/*.json (default: dry run)")
    p.add_argument("--gh", action="store_true", help="with --act: open GitHub issues for compliance violations via gh")
    p.add_argument("--promote", action="store_true", help="write ops/latest.json if the evals pass 100%%")
    p.add_argument("--out", type=Path, help="report path (default: ops/reports/<run-id>.json)")
    p.add_argument("--heuristic", action="store_true", help="skip the LLM even if ANTHROPIC_API_KEY is set")
    p.add_argument("--as-of", help="override the data clock (ISO 8601 UTC)")
    p.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.gh and not args.act:
        p.error("--gh requires --act")

    report = run(args.root, use_llm=not args.heuristic, act=args.act, gh=args.gh, as_of=args.as_of)
    out = args.out or args.root / "ops/reports" / f"{report['run']['id']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    out.write_text(text)
    (args.root / "ops/BRIEFING.md").write_text(briefing(report))

    results = evaluate(report, args.root)
    print(scorecard(results, f"{out.name} (mode={report['run']['mode']})"))
    print(f"report   {out}\nbriefing {args.root / 'ops/BRIEFING.md'}\nheadline {report['summary']['headline']}")
    if args.promote:
        if all(r["passed"] for r in results):
            (args.root / "ops/latest.json").write_text(text)
            print("promoted -> ops/latest.json")
        else:
            print("NOT promoted: evals must pass 100%", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
