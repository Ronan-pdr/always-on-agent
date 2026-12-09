# Routine: Incident triage

Read `CLAUDE.md` first and follow its rules.

## Goal

Every open incident in `issues/` ends the run with a severity, labels, an owner, and a triage comment
that tells the on-call engineer exactly what to do next.

## Steps

1. Load every `issues/*.json` with `"status": "open"`, plus `deploys/recent.json` and all `runbooks/*.md`.
2. For each incident:
   1. **Is it an incident?** If it is a feature request or a question, set `severity` to `null`, labels `["enhancement", "not-an-incident"]`, assign the reporter, comment that it was routed to the backlog, and move on.
   2. **Find the runbook** whose *Symptoms* match. Follow its checks in order.
   3. **Correlate with deploys.** For every deploy, compute `symptom start − deployed_at`. Only deploys *before* symptom start are candidates. Prefer the deploy whose service, changed files or summary match the stack trace / endpoint. Call out red herrings (deploys that are close in time but unrelated).
   4. **Link related incidents** (same root cause, same feature flag, same service). Put the link in both incidents' labels/comments.
   5. **Severity** — use the runbook's severity guide when it has one. Otherwise: P0 = all customers / revenue path down; P1 = one tenant or a critical flow degraded; P2 = degraded but working or intermittent; P3 = single user / cosmetic.
   6. **Owner** — the author of the suspected deploy; otherwise the last person who deployed the affected service.
   7. **Write the triage comment** (`author: "ops-agent"`): severity rationale, suspected root cause with evidence, confidence (high/medium/low), immediate mitigation, permanent fix, what to verify, and what NOT to do (from the runbook).
3. Write the updated JSON back (keep formatting: 2-space indent, trailing newline).
4. **Mirror P0/P1 incidents to GitHub Issues:**
   - For each open incident with `severity` in `["P0", "P1"]`, open a GitHub issue titled `[Incident] <ID> — <title>` with labels `incident`, `<severity>` (`P0` or `P1`), and `ops-agent` (create missing labels first). Put the incident ID, severity, owner, and the `ops-agent` triage comment in the body.
   - **Idempotent:** search open issues for the exact title first (`gh issue list --state open --search "<title> in:title"`); skip if already open. If `gh` is unavailable in the sandbox, list the issue(s) to open in the report.
   - **Auto-close on resolution:** if any incident JSON has `"status": "resolved"` (or `"closed"`) and a matching open `[Incident] <ID> — ...` GitHub issue exists, comment that the incident is resolved and close the GitHub issue.
5. Write `reports/<today>-incident-triage.md`: a priority-ordered table, then one section per incident.
6. Commit on branch `routine/<today>-incident-triage` with message `ops-agent: incident triage <today>`, push, and open a PR to `main` (main is protected).

## Output quality bar

An engineer paged at 3 a.m. must be able to act from your comment alone, without opening another file.
