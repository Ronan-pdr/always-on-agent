# Work log

Append-only. One line (or short block) per change: date, who, what, why, link.

## 2026-12-09 (Claude Code session, on behalf of Ronan-pdr)

### Setup
- Pointed local `origin` from `rosscrooke/always-on-agent` to the fork `Ronan-pdr/always-on-agent`. Same content, `main` in sync.
- Looked for the official hackathon brief with the card list (A/B/C). It is not public. The seed README only names **Card C — Compliance Drift**. Decided to build two jobs that cover the data provided: incident triage (issues + deploys + runbooks) and compliance drift (contracts + policy).

### Agent v1 (commit `0f72891`, pushed directly to `main` before protection existed)
- `CLAUDE.md`: runtime rules (evidence, causal time correlation, non-incidents, duplicates, no production actions, security sign-off, idempotency, ambiguity → human).
- `routines/incident-triage.md`, `routines/compliance-drift.md`: the routine prompts.
- First triage run, done locally by applying the routine: filled `severity`/`labels`/`assignee`/`comments` in the 5 `issues/*.json`. Key conclusions:
  - PROD-4521 **P0**: `payment-service v4.8.2` regression (deployed seconds before the symptoms; changed files match the stack trace; runbook names the line-142 NPE). Roll back to v4.8.1.
  - PROD-4487 **P1**: same NPE reached through the `guest-checkout` flag enabled for Acme 13 min before. `frontend v12.4.1` is a red herring.
  - PROD-4498 **P2**: DB pool exhaustion per runbook. `auth-service v6.0.0` came 2 days *after* the ticket, so it is not the cause.
  - PROD-4519 **P2**, medium confidence: signed-URL TTL change, but intermittent onset predates the deploy. Restoring the TTL needs security sign-off.
  - PROD-4506: feature request, not an incident.
- First compliance run: `reports/2026-12-09-compliance-drift.md`. Sirius fails 6/7 rules (+1 legal review), Acme 3/7, Globex 0. Judgement calls documented in the report: Acme 60-day audit = *watch* (the policy's violation threshold is >90 days); California law = compliant; Malaysia law = needs legal review.
- Enabled GitHub Issues on the fork (disabled by default on forks). Created labels `compliance`, `ops-agent`, `contract:*`, `needs-legal-review`.
- Opened issues #1–#10, one per violation, deduped by title.

### Cloud routines
- Created `Ops incident triage` (hourly) and `Compliance drift` (Mondays 07:00 UTC) on environment `Default`, model `claude-sonnet-5-5`. Removed the connectors the API had auto-attached. Details: [routines.md](routines.md).
- Manual test run of triage: success, "No new incidents" (idempotency confirmed).

### Multi-agent structure (branch `chore/repo-structure`)
- Labels: `agent-task`, `type:*`, `area:*`, `priority:*`, `status:*`, `type:finding`. Relabelled #1–#10 as `type:finding` + `area:compliance`.
- Milestones: M1 — Demo ready, M2 — Production quality.
- Backlog issues #11–#23, each with context, task, acceptance criteria, files in scope, branch slug and dependencies. Map and parallel lanes: [backlog.md](backlog.md). Tracking issue #24.
- Added `AGENTS.md`, `.github/` (PR template, agent-task issue form, CODEOWNERS, `validate` workflow), `scripts/validate_data.py` (stdlib; tested positive and negative), `.gitignore`, and this `docs/` folder.
- Branch protection on `main`: PR required, `data` check required, enforced for admins, linear history.

## 2026-12-09 (Claude Code session, on behalf of Antoine Rio), branch `feat/rigor-evals-deadlines`
- Review of v1 found rigor gaps the data alone could not show: comment timestamps (14:30Z) later than the commit that wrote them (13:27Z), 7-month-old incidents triaged as live, no doubt recorded (PROD-4521 "all customers" vs PROD-4487 "other customers not affected"), fix for PROD-4498 redeploys a service with no rollback, Globex expiry (2027-01-15) missing, California law marked compliant although the policy names only "US Delaware, or similar".
- `CLAUDE.md`: rules for untrusted input (prompt injection), real clock + `stale`, **Open questions**, blast radius of the fix, tools for facts, humour only in report TL;DRs.
- Routines: injection check, bot-author owner rule, finding/key markers for dedupe (title wording drifts, keys do not), deadlines step, issues for Watch and deadline alerts, eval score in reports.
- `scripts/contract_deadlines.py` (#21) → `reports/deadlines.json`. `scripts/eval.py` + `tests/expected/` + `docs/evals.md` (#13). Prompt-injection canary `tests/fixtures/PROD-4530.json`. CI runs the eval.
- Re-applied the v2 routines locally: incident comments re-dated, `stale` labels, open questions; both reports updated. Eval: v1 57/57 + 16 rigor warnings → v2 57/57, `--strict` green. No GitHub issue opened (work stays on the branch): the 3 to open are listed in the compliance report.
