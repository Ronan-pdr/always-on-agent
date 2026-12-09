# Architecture

## In one sentence
Two **Claude Code cloud routines** check out this repo on a schedule, read the synthetic enterprise data, follow the prompts in `routines/` under the rules in `CLAUDE.md`, and write their results back as commits/PRs (reports, triaged incidents) and as GitHub issues (compliance findings).

## Flow

```
                ┌───────────── schedule (cron) ─────────────┐
                ▼                                           ▼
  Routine "Ops incident triage"                Routine "Compliance drift"
  hourly at :28                                Mondays 07:00 UTC (08:00 Paris)
                │                                           │
   reads CLAUDE.md + routines/incident-triage.md   reads CLAUDE.md + routines/compliance-drift.md
                │                                           │
   inputs: issues/*.json                           inputs: contracts/*.md
           deploys/recent.json                             compliance-policy.md
           runbooks/*.md                                   previous reports/*-compliance-drift.md
                │                                           │
   outputs: triage fields in issues/*.json         outputs: reports/<date>-compliance-drift.md
            reports/<date>-incident-triage.md               one GitHub issue per violation
            → PR to main                                    → PR to main
```

## Repository layout

| Path | Owner | Content |
|---|---|---|
| `issues/*.json` | data + routine | Incidents. Humans/agents create them; the triage routine fills `severity`, `labels`, `assignee`, `comments`. |
| `deploys/recent.json` | data | Deploy log used for correlation. |
| `runbooks/*.md` | humans | Playbooks the routine must follow, including their *Don't* sections. |
| `contracts/*.md`, `compliance-policy.md` | humans | Contracts and the policy they are checked against. |
| `routines/*.md` | dev agents | The prompts the routines execute. Changing them changes the agent's behaviour. |
| `CLAUDE.md` | dev agents | Runtime rules for the routines (evidence, causality, idempotency, no prod actions). |
| `reports/` | routines only | One report per run: `YYYY-MM-DD-<routine>.md`. |
| `scripts/` | dev agents | Tooling: `validate_data.py` (run in CI). |
| `.github/` | dev agents | CI, PR template, issue template, CODEOWNERS. |
| `docs/` | everyone | This documentation. |

## Data contracts
- **Incident** (`issues/<ID>.json`): `id` (= file name), `title`, `status`, `severity` (`P0`–`P3` or `null`), `labels[]`, `assignee`, `opened_at`, `reporter`, `body`, `comments[]` of `{author, created_at, body}`. Enforced by `scripts/validate_data.py`; a formal JSON Schema is tracked in #15.
- **Deploy** (`deploys/recent.json` → `deploys[]`): `service`, `version`, `deployed_at`, `deployed_by`, `commit`, `summary`, `files_changed[]`, `rollback_available`, `last_known_good`.

## Key design choices
- **Prompts live in the repo**, not in the routine config. The routine config is a thin wrapper ("read CLAUDE.md, run routines/X.md"), so prompt changes are reviewed through PRs like code.
- **Idempotency**: the triage routine skips incidents that already carry an `ops-agent` comment, and the compliance routine searches for an existing issue title before opening one. Hourly runs therefore cost a few seconds when nothing changed.
- **The agent recommends, humans act**: rollbacks, config changes and security trade-offs are never executed.
- **Uncertainty is explicit**: every finding carries a confidence level, the evidence behind it, and the check that would confirm it.
