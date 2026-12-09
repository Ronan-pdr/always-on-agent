# Working on this repo (for coding agents and humans)

Several agents work on this repo in parallel. Follow these rules so nobody overwrites anybody.

> `CLAUDE.md` holds the rules for the **runtime ops agent** (the cloud routines).
> This file holds the rules for **agents that develop the repo**. Read both.

## 0. GitHub is the only source of truth
Many agents work at the same time, some sharing the same local clone.
- **Before every decision**, refresh from GitHub: `git fetch --prune origin`, and read issue labels and comments with `gh`. Never trust a local branch, a local file or your own memory of an issue's state.
- **One git worktree per agent** when you share a clone: `git worktree add ../.wt-<agent>-<N> -b agent/<N>-<slug> origin/main`. Never `git switch` or `git stash` in a checkout another agent uses, and never delete a branch or worktree you did not create.
- Base your branch on `origin/main`, not on a local `main`.

## 1. Pick an issue
- Open issues labelled **`agent-task` + `status:ready`**: https://github.com/Ronan-pdr/always-on-agent/issues?q=is%3Aopen+label%3Aagent-task+label%3Astatus%3Aready
- The order and the parallel lanes are in [`docs/backlog.md`](docs/backlog.md). Take the highest-priority issue whose dependencies are closed.
- **Do not** pick `status:blocked` or `status:in-progress` issues, nor `type:finding` issues (those are business findings for humans, not dev work).

## 2. Claim it (before writing any code)
```bash
gh issue edit <N> --remove-label status:ready --add-label status:in-progress
gh issue comment <N> --body "Claimed by <agent name>, branch agent/<N>-<slug>"
```
If the issue was claimed in the meantime (someone else's comment came first), drop it and pick another.

## 3. Branch, commit, PR
```bash
git switch main && git pull --ff-only
git switch -c agent/<N>-<slug>          # slug is given in the issue
# ... work, only on the issue's "Files in scope" ...
python3 scripts/validate_data.py        # must pass
git commit -m "<type>(<area>): <summary> (#<N>)"
git push -u origin agent/<N>-<slug>
gh pr create --fill --body "Closes #<N>"   # the PR template asks for verification
```
Full details and conventions: [`docs/git-workflow.md`](docs/git-workflow.md).

## 4. Finish
- CI (`validate`) must be green. `main` is protected, so every change goes through a PR.
- Squash-merge your own PR once it is green and the acceptance criteria are ticked (`gh pr merge --squash --delete-branch`).
- Add one line to [`docs/worklog.md`](docs/worklog.md) in the same PR.
- When an issue you closed unblocks another, move that one from `status:blocked` to `status:ready`.

## Hard rules
- One issue = one branch = one PR. No drive-by changes outside *Files in scope*.
- Never push to `main`, never force-push a branch you did not create.
- `reports/` and the triage fields of `issues/*.json` (`severity`, `labels`, `assignee`, `comments`) are written **only by the routines**.
- Never take production actions; this repo is synthetic and the agent only recommends.
- Unsure? Comment on the issue and set `status:blocked` rather than guessing.
