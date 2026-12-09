# Cloud routines

Managed at https://claude.ai/code/routines (pause, run now, delete, history). They run in Anthropic's cloud on a fresh checkout of `main`, so they never see local files.

| Routine | ID | Schedule (UTC) | Model | Prompt in repo | Connectors |
|---|---|---|---|---|---|
| Ops incident triage | `trig_01QwDJ8PjoSFzYCC6yo2DB4r` | `28 * * * *`, hourly at :28 | claude-sonnet-5-5 | `routines/incident-triage.md` | none |
| Compliance drift | `trig_0134yqyo1ANR8NnHcb1z3Xve` | `0 7 * * 1`, Monday 07:00 UTC = 08:00 Paris (winter), 09:00 Paris (summer) | claude-sonnet-5-5 | `routines/compliance-drift.md` | none |

Links: [triage](https://claude.ai/code/routines/trig_01QwDJ8PjoSFzYCC6yo2DB4r) · [compliance](https://claude.ai/code/routines/trig_0134yqyo1ANR8NnHcb1z3Xve)

Environment: `Default` (`env_015WKhGyQHARFDfm4Q8NYwXM`, Anthropic cloud). Allowed tools: Bash, Read, Write, Edit, Glob, Grep.

## What the routine config contains
Only a thin wrapper. The real instructions are the repo files, so they are versioned and reviewed through PRs:
- triage: "Read CLAUDE.md, run routines/incident-triage.md, only incidents without an `ops-agent` comment, otherwise answer *No new incidents* and do not commit; push to main if allowed, else branch + PR; never take production actions."
- compliance: "Read CLAUDE.md, run routines/compliance-drift.md; if nothing changed since the last report answer *No compliance drift*; dedupe issues by title; if `gh` is unavailable, list issues to open in the report; push to main if allowed, else branch + PR."

Since `main` is protected, routine output arrives as **PRs**.

## Operate them
- **Run now**: the *Run now* button on the routine page, or from a Claude Code session: `RemoteTrigger {action: "run", trigger_id: "<id>"}`.
- **Debug a run**: `RemoteTrigger list_runs` then `get_run_log <session_id>`, or open the session link.
- **Pause**: toggle *Enabled* on the routine page. Pause the hourly triage after the hackathon to save usage.
- **Change the prompt**: edit `routines/*.md` through a PR. Edit the routine config itself only to change schedule, model or connectors, and record the change in [worklog.md](worklog.md).

Note: on creation the API attached every claude.ai connector of the account (Gmail, Drive, Salesforce…). They were removed on purpose (`clear_mcp_connections`). Re-add only what an issue needs, e.g. Gmail for #22.

## Test log

| Date (UTC) | Routine | Scenario | Result | Session |
|---|---|---|---|---|
| 2026-12-09 13:29 | triage | Manual *Run now* after the first local triage (all 5 incidents already triaged) | ✅ success in 3 s: answered "No new incidents", no commit (idempotency OK) | https://claude.ai/code/session_012BwQGhnL5BbZvL3pZdSchr |
| — | triage | New incident, write path + PR | ⏳ to do in #11 | |
| — | compliance | New contract, issue creation from the cloud | ⏳ to do in #12 | |
