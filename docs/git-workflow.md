# Git workflow

## Remotes
- `origin` = https://github.com/Ronan-pdr/always-on-agent (our fork, the only place we push).
- Upstream (read-only): https://github.com/rosscrooke/always-on-agent, the original hackathon seed.

## Branches

| Branch | Who | Purpose |
|---|---|---|
| `main` | nobody directly | Protected. Changes arrive only through PRs with a green `validate` check. |
| `agent/<issue>-<slug>` | dev agents | One branch per issue, e.g. `agent/13-evals`. The slug is written in the issue. |
| `routine/<date>-<routine>` (or `claude/...`) | cloud routines | Routine output when they cannot push to `main`. |
| `chore/<slug>`, `docs/<slug>` | humans | Small maintenance without an issue. |

Always branch from an up-to-date `main` (`git pull --ff-only`). Rebase, don't merge `main` into your branch: `git fetch && git rebase origin/main`.

## Commits
[Conventional Commits](https://www.conventionalcommits.org) style, with the issue number at the end:

```
feat(triage): mirror P0/P1 incidents to GitHub issues (#16)
test(evals): add golden triage expectations (#13)
ci: run evals on pull requests (#14)
docs: add demo script (#17)
```
Types: `feat`, `fix`, `test`, `ci`, `docs`, `chore`. Areas: `triage`, `compliance`, `routines`, `demo`, `evals`.
Routine commits keep their own format: `ops-agent: incident triage <date>`.

## Pull requests
- The title follows the commit format and the body says `Closes #<N>`, which closes the issue on merge.
- The template (`.github/PULL_REQUEST_TEMPLATE.md`) asks how you verified the change: fill it with real commands and output.
- **Squash merge** only, and delete the branch on merge (`gh pr merge --squash --delete-branch`).
- Merge when CI is green and every acceptance criterion in the issue is ticked.

## Branch protection on `main`
- Pull request required (0 approvals: agents share one GitHub account and cannot approve their own PRs).
- Required status check: `data` (workflow `validate`).
- Applies to admins too, so nobody pushes straight to `main`, including the routines.
- Linear history (squash only), no force-push, no deletion.

## Labels

| Family | Values | Meaning |
|---|---|---|
| kind | `agent-task` | Dev work an agent can pick up |
| | `type:finding` | Business finding produced by the agent (e.g. a contract violation). Not dev work. |
| type | `type:feature`, `type:test`, `type:ci`, `type:docs`, `type:chore` | Nature of the work |
| area | `area:triage`, `area:compliance`, `area:routines`, `area:demo` | Part of the system |
| priority | `priority:high`, `priority:medium`, `priority:low` | Order of work |
| status | `status:ready` → `status:in-progress` → (closed) / `status:blocked` | Coordination between agents |
| routine output | `compliance`, `ops-agent`, `contract:<vendor>`, `needs-legal-review` | Set by the compliance routine |

## Milestones
- **M1 — Demo ready**: everything needed for a reliable live demo.
- **M2 — Production quality**: evals, CI, event-driven triggers, notifications.

## Avoiding conflicts between parallel agents
- **GitHub is the source of truth.** `git fetch --prune` and re-read issues before acting. Use one `git worktree` per agent in a shared clone (see `AGENTS.md` §0).
- Each issue lists its **Files in scope**. Two `status:ready` issues touching the same file are placed in the same lane in [backlog.md](backlog.md), so do them in sequence.
- Shared hot spots: `README.md`, `CLAUDE.md`, `routines/incident-triage.md`, `docs/routines.md`. Keep edits there small and rebase right before opening the PR.
- `docs/worklog.md` is append-only: add your line at the end, which keeps merge conflicts trivial.
