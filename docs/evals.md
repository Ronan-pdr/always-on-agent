# Agent Evaluations

`scripts/eval.py` provides deterministic regression testing for both Always-On Ops Agent routines.
Whenever prompts (`routines/*.md`, `CLAUDE.md`) or runtime outputs change, run the eval suite to verify accuracy has not degraded.

## Usage

```bash
python3 scripts/eval.py
```

Optional overrides for testing modified copies of the data:

```bash
python3 scripts/eval.py --issues-dir /tmp/test-issues --compliance-report reports/2026-12-09-compliance-drift.md
```

## What is checked

1. **Incident triage** (`tests/expected/triage.json`):
   - Presence of an `ops-agent` triage comment
   - Incident vs. feature-request classification (`is_incident`)
   - Exact `severity` (`P0`–`P3` or `null`)
   - Exact `assignee`
   - Causal `root_cause_deploy` (`service@version`) cited in the triage comment
   - Cross-incident links (`related:<ID>`)
2. **Compliance drift** (`tests/expected/compliance.json`):
   - Every contract × policy rule verdict (`compliant`, `violation`, `watch`, `legal`) in the latest `reports/*-compliance-drift.md` matrix.

Exit code is `0` when 100% of checks pass and `1` with a field-by-field diff on any mismatch.
