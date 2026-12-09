# Backlog

Live list: https://github.com/Ronan-pdr/always-on-agent/issues?q=is%3Aopen+label%3Aagent-task
Tracking issue: #24 (pinned).

## M1 — Demo ready

| # | Task | Priority | Depends on | Lane |
|---|---|---|---|---|
| #11 | Validate the incident-triage routine end-to-end on a new incident | high | — | A |
| #12 | Validate the compliance routine can open and dedupe GitHub issues from the cloud | high | — | B |
| #16 | Mirror P0/P1 incidents to GitHub Issues | medium | — | A (after #11) |
| #18 | Build a static status dashboard | medium | — | C |
| #17 | Write the 5-minute demo script and pitch | high | #11, #12 | D |

## M2 — Production quality

| # | Task | Priority | Depends on | Lane |
|---|---|---|---|---|
| #13 | Golden expected results and eval script | high | — | E |
| #15 | JSON Schemas for incidents and deploys, enforced in CI | medium | — | F |
| #21 | Track contract renewal and notice deadlines | medium | — | B (after #12) |
| #14 | Run evals in CI on every PR | medium | #13 | F (after #15) |
| #19 | Trigger triage on push instead of hourly | medium | #11 | G |
| #20 | Trigger compliance on contract/policy change | low | #12 | G (after #19) |
| #22 | Email on-call on new P0 | low | #11 | A (after #16) |
| #23 | Draft a runbook when an incident matches none | low | #11 | A (after #22) |

## Lanes (what can run in parallel)
A lane is a set of issues that touch the same files, so they must be done one after the other. Different lanes can run at the same time.

| Lane | Shared files | Order |
|---|---|---|
| A: triage prompt | `routines/incident-triage.md`, `CLAUDE.md`, `issues/` | #11 → #16 → #22 → #23 |
| B: compliance prompt | `routines/compliance-drift.md`, `contracts/` | #12 → #21 |
| C: dashboard | `scripts/build_dashboard.py`, `site/`, `README.md` | #18 |
| D: demo | `docs/demo.md` | #17 |
| E: evals | `tests/`, `scripts/eval.py` | #13 |
| F: CI | `.github/workflows/validate.yml`, `scripts/validate_data.py` | #15 → #14 |
| G: triggers | `docs/routines.md`, routine config | #19 → #20 |

**Day-one parallel start (5 agents):** #11, #12, #13, #15, #18.

## Not dev work
Issues #1–#10 (`type:finding`) are contract violations found by the agent. They are for legal/procurement and stay open until each contract is renegotiated.
