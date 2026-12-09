# Always-On Ops Agent: pitch & 3-minute demo

## One line
An agent that watches production while you sleep. It correlates incidents with deploys, separates root causes from red herrings, audits vendor contracts against policy, and hands humans a short list of decisions to approve. It never executes risky actions by itself.

## Why it is different
| Typical "AI ops bot" | This agent |
|---|---|
| Summarises each ticket in isolation | Clusters tickets by **root cause** (PROD-4487 + PROD-4521 = one bug) |
| Blames the most recent deploy | Uses **time-ordering as a hard constraint**: auth v6.0.0 shipped *after* PROD-4498 opened, so it is ruled out |
| Confident about everything | **Calibrated confidence**: PROD-4519 only partially matches the runbook, so it gets 0.6 and a "verify first" step |
| Everything is an incident | Routes PROD-4506 (a feature request) **out of the incident queue** |
| Free-text answers | **Schema-validated report**. Every claim carries a verbatim evidence quote, and the evals check each quote exists in its source file |
| Acts autonomously | **Human-in-the-loop**: rollbacks are proposed, never executed. Every action is logged |
| One-shot | **Always-on**: a scheduled routine plus a state fingerprint, so each run reports only what changed |

## Architecture
```
 ┌──────── scheduled Claude Code routine (every 15 min) ────────┐
 │  repo data ─► deterministic tools ─► Claude (Opus 5.5)         │
 │  issues/       deploy window,        triage + root-cause       │
 │  deploys/      stack↔files match,    reasoning, tool use       │
 │  runbooks/     timeline, state diff                            │
 │  contracts/ ──────────────────────► Claude (Sonnet 5.5) ×N     │
 │                                      clause extraction, ‖      │
 │                    ▼                                           │
 │   schema validation → evals gate → ops/latest.json + BRIEFING  │
 │                    ▼                                           │
 │   PR with briefing · annotated issues · compliance issues      │
 └───────────────────────────────────────────────────────────────┘
                     ▼
           dashboard/ (command center, approve/reject)
```
Design principle: **tools establish facts, the model makes judgments, evals keep both honest.**
If the API is unavailable, a heuristic mode produces the same schema, so the pipeline never goes dark.

## 3-minute demo script
1. **(0:00) Hook.** "It's 07:34. Acme's CTO is on a call in 24 minutes. Five tickets are open. Here's what our agent did before anyone woke up." Open the dashboard and point at the countdown.
   Then let **"How the agent reasoned"** replay at 2×: Opus reads the tickets, checks the deploys before each one, matches stack traces and runbooks; the guardrails verify every quote; Sonnet audits each contract. The evidence board fills in live.
2. **(0:30) Root cause.** Open the guest-checkout cluster. Two tickets, one bug. Show the timeline: payment v4.8.2 → NPE in 14 min; the cohort-B flag flip → Acme down in 13 min. The frontend deploy is visibly ruled out.
3. **(1:15) Judgment.** PROD-4498: the "obvious" suspect (auth v6.0.0) shipped two days *after* the issue, so the agent rules it out. PROD-4519: medium confidence, verify by region first, and the security sign-off caveat. PROD-4506: not an incident.
4. **(1:50) Compliance.** Heatmap: Globex clean (the control), Sirius with 6 violations plus a governing-law warning, Acme with 3 violations and 3 warnings. Point out the judgment: Malaysia has a data protection law (PDPA) but isn't on the policy's list, so the agent flags it for legal review instead of overclaiming.
5. **(2:20) Trust.** Run `python -m evals.run`: the scorecard shows every trap caught and every quote verified against its source. Approve one action in the UI. "It proposes, you decide."
6. **(2:45) Always-on.** Show the routine prompt and the PR it opens on each run. Close: "Your 3am on-call, minus the 3am."

## Run it
```bash
python -m agent.ops_agent            # analyse (LLM if ANTHROPIC_API_KEY, else heuristic)
python -m evals.run                  # scorecard
open dashboard/dist/index.html       # command center
```
