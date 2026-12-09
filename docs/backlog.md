# Backlog

**North star: the live demo.** Read [demo-plan.md](demo-plan.md) first. Anything the audience sees comes before anything they don't.

Live list: https://github.com/Ronan-pdr/always-on-agent/issues?q=is%3Aopen+label%3Aagent-task
Tracking issue: #24 (pinned).

## M1 — Demo ready (do this first)

| # | Task | Priority | Depends on | Lane | Storyboard |
|---|---|---|---|---|---|
| #18 | **War-room dashboard**: live, full-screen (the demo's main screen) | high | — | C | 0:00 → 4:00 |
| #26 | **Live incident injector**: one command triggers the show | high | — | H | 0:20, 3:00 |
| #25 | **Demo reset**: pre-demo state restored in one command | high | — | H (after #26) | reliability |
| #11 | Validate triage routine end-to-end (write path, PR) | high | — | A | 1:30 |
| #12 | Validate compliance routine issue creation from the cloud | high | — | B | 3:00 |
| #19 | Routine fires **by itself** on push (no Run now) | high | #11 | G | 0:35 |
| #22 | **Phone buzzes on stage** on P0 | high | #11 | A (after #16) | 1:35 |
| #21 | Contract deadlines (Globex expires 2027-01-15) and `reports/deadlines.json` | high | — | B (after #12) | 3:40 |
| #16 | Mirror P0/P1 incidents to GitHub Issues | medium | — | A (after #11) | 1:45 |
| #20 | Compliance fires on contract push | medium | #12 | G (after #19) | 3:00 |
| #17 | Demo script, measured numbers, backup video | high | #11, #12, #18, #25, #26 | D | all |

## M2 — Production quality

| # | Task | Priority | Depends on | Lane |
|---|---|---|---|---|
| #13 | Golden expected results and eval script | high | — | E |
| #15 | JSON Schemas enforced in CI | medium | — | F |
| #14 | Evals in CI | medium | #13 | F (after #15) |
| #23 | Draft a runbook when none matches | low | #11 | A (after #22) |

## Lanes (what can run in parallel)
A lane is a set of issues that touch the same files, so they must be done one after the other. Different lanes can run at the same time.

| Lane | Shared files | Order |
|---|---|---|
| A: triage prompt | `routines/incident-triage.md`, `CLAUDE.md`, `issues/` | #11 → #16 → #22 → #23 |
| B: compliance prompt | `routines/compliance-drift.md`, `contracts/` | #12 → #21 |
| C: dashboard | `site/`, `.github/workflows/pages.yml`, `README.md` | #18 |
| D: demo script | `docs/demo.md` | #17 |
| E: evals | `tests/expected/triage.json`, `tests/expected/compliance.json`, `scripts/eval.py` | #13 |
| F: CI | `.github/workflows/validate.yml`, `scripts/validate_data.py` | #15 → #14 |
| G: triggers | `docs/routines.md`, routine config | #19 → #20 |
| H: demo tooling | `scripts/inject_incident.py`, `scripts/scenarios/`, `scripts/demo_reset.sh`, `tests/expected/demo-scenarios.json` | #26 → #25 |

**Day-one parallel start (6 agents):** #18, #26, #11, #12, #13, #15.

## Not dev work
Issues #1–#10 (`type:finding`) are contract violations found by the agent. They are for legal/procurement and stay open until the contracts are renegotiated. They also make a good visual in the demo: a wall of findings opened by the agent.
