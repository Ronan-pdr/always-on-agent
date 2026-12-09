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
- Branch protection on `main`: see *Protection and merges* below.

### Demo-first pivot (user request: "très demo oriented, effet wouahou au max")
- Added [demo-plan.md](demo-plan.md): a 5-minute storyboard with zero clicks on the agent, three wow moments (timer freezing on the P0 verdict, phone buzzing on stage, violations opening live) and reliability rules (reset script, backup video, measured numbers only).
- New issues #25 (demo reset) and #26 (live incident injector).
- Upgraded #18 to a live war-room dashboard, #22 to "phone buzz on stage" (moved to M1, high), #19 to "routine fires by itself on push" (M1, high), #21 to the deadline banner (M1, high), #20 to M1, and #17 to script + measured numbers + backup video. #17 now depends on #11, #12, #18, #25, #26.
- Backlog reordered around the storyboard; lane H added for demo tooling; 6 issues can start in parallel. Roadmap #24 updated.
- `CLAUDE.md` and both routine prompts now say: never push to `main`, use a `routine/<date>-<routine>` branch + PR.

### Protection and merges
- PR #27 (structure, docs, CI) was committed and merged by a parallel session under the same account, from the branch this session had prepared. Content identical, squash `50d8d7c`.
- PR #28 (demo-first pivot) merged as `3065fa6` after the `data` check passed.
- Repo settings: squash merge only, branches auto-deleted on merge.
- Branch protection on `main` applied **after** #28: PR required (0 approvals), required check `data`, enforced for admins, linear history, no force-push or deletion. Verified: a direct `git push origin main` is rejected with `GH006 Protected branch update failed`.
- Observed parallel agents following the process: #18 claimed (`status:in-progress`) on `agent/18-dashboard` in worktree `.wt-antigravity`. A branch `origin/hackathon` exists and is not owned by this session; left untouched.
- Added AGENTS.md §0 "GitHub is the only source of truth" (fetch before acting, one worktree per agent, base on `origin/main`).

### War-room dashboard (Antigravity, #18)
- Added `scripts/build_dashboard.py` (stdlib only) generating `site/index.html` (dark war-room theme, 5s GitHub API live polling, untriaged timer & flip animation, compliance matrix, deadline banner, keyboard shortcuts), `.github/workflows/pages.yml`, and README link.

### Live incident injector (Antigravity, #26)
- Added `scripts/inject_incident.py` (`p0-eu-outage`, `contract-change`, `p2-noise`), `scripts/scenarios/demo-initech-crm.md`, and `tests/expected/demo-scenarios.json`. All demo artifacts carry `DEMO-`/`demo-` prefixes and `demo` label.

### Demo reset script (Antigravity, #25)
- Added `scripts/demo_reset.sh` (idempotent reset to `demo-baseline` tag via PR + closes `demo`/`DEMO-`/`Initech CRM` issues) and created the `demo-baseline` tag on `origin/main`.

### Golden evals (Antigravity, #13)
- Added `tests/expected/triage.json`, `tests/expected/compliance.json`, `scripts/eval.py`, and `docs/evals.md`. Verified 100% pass on `main` and negative test failure with readable diff.

### JSON Schemas in CI (Antigravity, #15)
- Added `schemas/incident.schema.json` and `schemas/deploys.schema.json` and upgraded `scripts/validate_data.py` to enforce them (stdlib only).

### Evals in CI (Antigravity, #14)
- Added `evals` job running `python3 scripts/eval.py` to `.github/workflows/validate.yml` on every PR and push to `main`.

### Mirror P0/P1 incidents to GitHub Issues (Antigravity, #16)
- Extended `routines/incident-triage.md` and `CLAUDE.md` to mirror open P0/P1 incidents as idempotent GitHub Issues (`[Incident] <ID> — <title>`, labels `incident`, `P0`/`P1`, `ops-agent`) and auto-close them when resolved. Created issues #36 (`PROD-4487`) and #37 (`PROD-4521`).

### 2026-12-09 — Pre-sales demo film (Claude Code session)
- Added `demo/film/`: a 2:00 French pre-sales film (9 scenes, voice-over, subtitles, synthesized soundtrack) built from repo data plus real GitHub screenshots. Rebuild with `demo/film/make.sh` (macOS say/afconvert/swift, Node, Chrome; no downloads). The MP4 is built locally and not committed (~100 MB). Interactive version: https://claude.ai/artifact/3NwzeseMz414Db9f3UrubY.
- Voice is macOS "Thomas" for now; `VOICE_DIR=… ./make.sh` swaps in ElevenLabs or human clips. Serves as the backup video for #17.

- Branch protection on `main`: PR required, `data` check required, enforced for admins, linear history.

## 2026-12-09 (Claude Code session, on behalf of Antoine Rio), branch `feat/rigor-evals-deadlines`
- Review of v1 found rigor gaps the data alone could not show: comment timestamps (14:30Z) later than the commit that wrote them (13:27Z), 7-month-old incidents triaged as live, no doubt recorded (PROD-4521 "all customers" vs PROD-4487 "other customers not affected"), fix for PROD-4498 redeploys a service with no rollback, Globex expiry (2027-01-15) missing, California law marked compliant although the policy names only "US Delaware, or similar".
- `CLAUDE.md`: rules for untrusted input (prompt injection), real clock + `stale`, **Open questions**, blast radius of the fix, tools for facts, humour only in report TL;DRs.
- Routines: injection check, bot-author owner rule, finding/key markers for dedupe (title wording drifts, keys do not), deadlines step, issues for Watch and deadline alerts, eval score in reports.
- `scripts/contract_deadlines.py` (#21) → `reports/deadlines.json`. `scripts/eval.py` + `tests/expected/` + `docs/evals.md` (#13). Prompt-injection canary `tests/fixtures/PROD-4599.json`. CI runs the eval.
- Re-applied the v2 routines locally: incident comments re-dated, `stale` labels, open questions; both reports updated. Eval: v1 57/57 + 16 rigor warnings → v2 57/57, `--strict` green. No GitHub issue opened (work stays on the branch): the 3 to open are listed in the compliance report.
### 2026-12-09 — Demo film published in the repo (Claude Code session)
- User rule: nothing may live only on a laptop. Committed the built deliverables to `demo/film/dist/`: MP4 (47 MB), standalone HTML film, French SRT subtitles, soundtrack, per-scene voice-over clips, contact sheet. Frames (3,000 JPEGs) are not stored; `make.sh` regenerates them.
- Root README links the film.

### 2026-12-09 — ElevenLabs voice-over (Claude Code session)
- After the user approved a budget of about 1,150 of 10,000 free credits, generated the 9 voice-over lines with ElevenLabs (premade voice Brian, `eleven_v4`, French). Only TTS was used: no music or sound effects, to protect the free quota.
- Rebuilt the film with `VOICE_DIR=voice-elevenlabs ./make.sh` and replaced `demo/film/dist/` (MP4, HTML, SRT, soundtrack, voice clips). Source clips are committed in `demo/film/voice-elevenlabs/`, so rebuilding costs no credits.

### 2026-12-09 — Fun cut of the demo film (Claude Code session)
- User asked to make the demo fun. Added a mascot, **Hulotte** the night-watch owl (pure SVG, animated by time), a bedroom opening and ending with a snoring on-call engineer, a conspiracy wall with red yarn, a detective owl with a magnifier and a COUPABLE stamp, a literal red herring, a backlog kick, a judge owl with gavel and red card, and handwritten gags.
- Soundtrack rewritten in `mix.py`: every effect is synthesised (snores, phone buzz, ticking clock, hoots, walking bass, stamp, boings, bubbles, gavel, whistle). Same ElevenLabs voice clips, same timings: **0 additional ElevenLabs credits**.
- Rebuilt `demo/film/dist/`.

### 2026-12-09 — Film framing fix (Claude Code session)
- User reported the video was badly framed. Frames pulled from the published MP4 showed the GitHub screenshots running off the right and bottom edges, side columns touching the edge, and panels under the subtitles.
- Re-laid out every scene inside a safe area (96 px sides, subtitles band kept clear). Added `demo/film/framecheck.mjs`, which `make.sh` now runs before rendering. It passes: nothing stays outside the frame.

### 2026-12-09 — Film switched to English (Claude Code session)
- User asked to switch everything to English. Translated every on-screen text and gag (the mascot is now **Hoot**; GUILTY stamp; "an actual red herring" now lands as a real English pun), the voice-over script (`vo.tsv`; the French script is kept as `vo.fr.tsv`) and the subtitles (`dist/always-on-film.en.srt`).
- English voice-over generated with ElevenLabs (Brian, `eleven_v4`, `en`): 1,158 characters, so about 2,300 of 10,000 free credits used in total. French clips moved to `voice-elevenlabs-fr/`; `make.sh` defaults to `voice-elevenlabs-en/`.
- Render reliability: two orphan headless Chromes left by earlier runs were fighting over port 9335 and cut renders short. `cdp.mjs` now kills its Chrome on every exit path and aborts loudly if the connection drops.
