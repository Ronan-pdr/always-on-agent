# Always-On Ops Agent

```
 issues/ deploys/ runbooks/ ──► loader ──► deterministic tools ──────────────┐  facts: deltas, causal order,
 contracts/ policy                          (tools.py)                       │  frame↔file matches, runbooks
                                               │                             ▼
                       ┌── Opus 5.5 tool loop (llm.py) ── submit_triage ──► validator ──✗──► repair (≤3) ──► heuristic.py
                       │                                                     │ ✓              (no key / API down)
                       ├── Sonnet 5.5 × N contracts, parallel (compliance.py) ─► quote check ──✗──► rule-based review
                       ▼
                 report.py ─► schema.Report ─► ops/reports/<run>.json, ops/BRIEFING.md, ops/state.json (diff)
                       │
                       ├─► evals (evals/run.py) ── 100% ──► --promote ──► ops/latest.json (dashboard contract)
                       └─► actions.py: dry-run │ --act: annotate issues/*.json │ --act --gh: compliance GitHub issues
```

**Run:** `python -m agent.ops_agent [--act] [--gh] [--promote] [--out PATH] [--heuristic]` · evals: `python -m evals.run [report.json]`

## Design decisions
- **Tools for facts, the model for judgment.** Timestamps, deltas, "was this deploy before or after the issue",
  stack-frame ↔ `files_changed` matches and runbook ranking are plain Python. Claude decides cause, severity,
  links and what is ruled out, citing the tool output. Arithmetic never goes through the model.
- **Evidence grounding.** Every claim carries a quote + source path. `grounding.py` checks each quote appears
  verbatim in that file; the validator rejects ungrounded quotes, invented deploys, a "cause" deployed after the
  issue, asymmetric links and severity on non-incidents, and hands the errors back to the model to repair.
- **Evals are the gate.** `evals/run.py` encodes each trap in the data (linked NPE + flag flip, frontend red
  herring, auth v6.0.0 deployed after the issue, medium confidence on uploads, feature request ≠ incident,
  Globex/Sirius/Acme compliance) plus the hallucination check. `--promote` only writes `ops/latest.json` at 100%.
- **Always degrade, never fail.** No API key, an API error, a refusal or 3 failed repairs → the heuristic path
  (same tools, explicit rules) per stage. `run.mode` says `llm` or `heuristic`; `run.degraded` lists stages that
  fell back. Server-side model fallbacks are enabled on every request.
- **Always-on.** `ops/state.json` fingerprints every issue, deploy and contract (ignoring the agent's own
  annotations). `run.changes = {since_run, new, changed, removed}` tells on-call what moved since the last run.
- **Human in the loop.** The agent can only annotate issues and open compliance tickets, and only with `--act`
  (`--gh` for GitHub). Rollbacks, flag flips and config changes have no executor: `requires_human` actions are
  logged as `needs_human` in `actions_log`. Writes are idempotent (one agent comment per issue, deduped tickets).
- **Visible reasoning.** `report.trace` records every tool call (deterministic summaries), model text, submit attempt
  and guardrail verdict; `source` is `live`, `replayed` (`backfill_trace.py`) or `heuristic`. No step is invented.
- **Small on purpose.** Manual tool loop on the Messages API, pydantic for the contract, no framework.
