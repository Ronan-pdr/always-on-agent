# Hackathon status — Always-On Ops Agent (resume file)

> If the session dies: read this file, then `git log --oneline`. Branch: `hackathon` (pushed to origin).
> Every phase ends with a commit + push, so the last pushed state is always demo-able.

## Architecture (contract between components)
- `ops/latest.json` — THE contract. Schema in `ops/SCHEMA.md`. Written by the agent, read by the dashboard.
  The seed file is a hand-verified reference analysis (also the golden answer for evals).
- `agent/` — Python ops agent: deterministic tools (correlation, timeline) + Claude API tool-use loop
  (Opus 5.5 for triage reasoning, Sonnet 5.5 for clause extraction). Falls back to a heuristic mode with no API key.
- `evals/` — golden checks: the traps in the data (see below). `python -m evals.run`.
- `.claude/routines/ops-agent.md` — prompt for the scheduled Claude Code routine (always-on part).
- `dashboard/index.html` — single-file UI, reads `ops/latest.json` (embedded fallback copy).

## Traps in the data (what a good agent must get right)
1. PROD-4487 (Acme, tenant-specific) + PROD-4521 (NPE PaymentService.java:142) = same root cause:
   payment-service v4.8.2 guest checkout NPE; Acme hit when tenant-config v3.2.1 enabled `guest-checkout` for cohort B at 07:12 (13 min before).
   Fastest mitigation = flag off for cohort B; fix = null check at :142 / rollback to v4.8.1. Frontend v12.4.1 is a red herring.
2. PROD-4498 auth 502: auth-service v6.0.0 (May 14) is AFTER the issue (May 12) → not the cause. Runbook: pool 30→60, don't scale pods.
3. PROD-4519 uploads: signing-service v2.1.4 TTL 300s is suspect, but symptoms started ~1 day before → medium confidence, check regions first; revert needs security sign-off.
4. PROD-4506 is a feature request, not an incident → no severity.
5. Contracts: Globex clean (control). Sirius violates all 7 rules. Acme: residency, subprocessors (post-hoc), breach 96h = violations; governing law California + audit 60d = warnings.

## Phases
- [x] P0 branch + schema + reference report
- [x] P1 agent (python) + evals + routine prompt — evals 14/14 on reference and heuristic; LLM path untested (no ANTHROPIC_API_KEY)
- [x] P2 dashboard UI (sub-agent B) — published: https://claude.ai/artifact/74RgL2gQvxM944SqqSZC68 (slug 3111458c-3e87-404e-b364-56cc4662fec5, republish from dashboard/dist/index.html)
- [x] P3 integrated (schedule/next_run_at in run), dashboard republished, PITCH.md + README
- [ ] P4 optional: live LLM run with a key (`--promote`), schedule the routine (/schedule), open PR, rehearse demo
