# Demo plan: the target every agent builds toward

**Priority rule:** anything the audience *sees* comes before anything they don't. When choosing between two issues, take the one that makes the live demo more striking or more reliable.

## The storyboard (5 minutes, zero clicks on the agent)

| Time | On screen | What the audience feels | Built by |
|---|---|---|---|
| 0:00 | **War-room dashboard**, full screen, dark, everything green. Caption: *"3:07 a.m. Nobody on-call is awake."* | Calm before the storm | #18 |
| 0:20 | Presenter types **one command**: `python3 scripts/inject_incident.py p0-eu-outage`. It pushes a deploy and a new incident. | "That's all he did?" | #26 |
| 0:30 | A red **UNTRIAGED** card slams onto the dashboard and a **live timer** starts. | Tension | #18 |
| 0:35 | The routine fires **by itself** from the GitHub push, with no button pressed. The dashboard shows *"Agent investigating…"* | It's alive | #19 |
| 1:30 | The card flips to **P0**: root cause = the deploy pushed 2 minutes before, rollback command, confidence HIGH, rejected red herring. **The timer freezes (target: under 90 s, measured in rehearsal).** | Wow #1 | #11, #18 |
| 1:35 | **The presenter's phone buzzes on stage**: P0 email from the agent. The presenter holds it up. | Wow #2 | #22 |
| 1:45 | A GitHub issue `[Incident] …` appears, already assigned to the right person. | It plugs into real tools | #16 |
| 2:15 | Zoom on the triage comment: the runbook's **"Do NOT"** respected, the red herring explained. | Trust | #11 |
| 2:45 | Switch to the **compliance wall**: contract × rule matrix, Sirius a block of red. | Second use case | #18 |
| 3:00 | `inject_incident.py contract-change` pushes a new contract, and 2 violation issues open **live**. | Wow #3 | #12, #20 |
| 3:40 | Banner: *"Globex contract expires 2027-01-15, N days from now."* Nobody had asked. | Proactive | #21 |
| 4:00 | **Headline numbers**: time to triage (measured) vs a sourced human baseline; 10 contract violations; 0 human actions. | Value | #17, #18 |
| 4:30 | Closing meta-wow: *"This repo was built by a team of AI agents in parallel"*, showing the PR graph and issues #11–#26 closed by agents. | Mic drop | everyone |

## Reliability (a demo that fails is not a wow)
- **Backup film ready**: a 2:00 pre-sales film with voice-over lives in [`demo/film/`](../demo/film/README.md) (web version + locally built MP4).
- `bash scripts/demo_reset.sh` restores `issues/`, `deploys/recent.json`, `contracts/`, and `reports/` to the `demo-baseline` tag via PR and closes any `demo` / `DEMO-` / `Initech CRM` GitHub issues in one idempotent command (#25). Pass `--dry-run` to preview.
- Every live step has a fallback: a pre-recorded video of the full run and screenshots (#17).
- Rehearse 3 times end to end. Measure real routine latency and put the measured number on the slide, never a guess.

## Visual identity (dashboard, slides)
- Dark war-room theme with one accent colour per severity (P0 red, P1 orange, P2 yellow, ok green).
- Large type readable from the back of the room: 48 px minimum for timers and severities.
- Motion only where it carries meaning: card arrival, severity flip, timer freeze.
