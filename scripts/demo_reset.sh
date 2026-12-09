#!/usr/bin/env bash
# Restore the pre-demo state in one command (#25).
#
# Usage:
#   bash scripts/demo_reset.sh [--dry-run] [--tag <tag>]
#
# Restores issues/, deploys/recent.json, contracts/, and reports/ from the
# `demo-baseline` tag via a PR (main is protected), and closes any open
# GitHub issues labelled `demo` or referencing `DEMO-` / `Initech CRM`.
set -euo pipefail

DRY_RUN=false
BASELINE_TAG="demo-baseline"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=true; shift ;;
    --tag) BASELINE_TAG="$2"; shift 2 ;;
    *) echo "Usage: $0 [--dry-run] [--tag <tag>]" >&2; exit 2 ;;
  esac
done

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

git fetch origin --tags --quiet

if ! git rev-parse --verify "refs/tags/${BASELINE_TAG}" >/dev/null 2>&1; then
  echo "Error: tag '${BASELINE_TAG}' not found. Create it with: git tag ${BASELINE_TAG} origin/main && git push origin ${BASELINE_TAG}" >&2
  exit 1
fi

echo "==> Resetting demo state to tag '${BASELINE_TAG}' (dry_run=${DRY_RUN})"

# 1. Close demo GitHub issues
DEMO_ISSUES=$(gh issue list --state open --json number,title,labels \
  --jq '.[] | select((.labels | map(.name) | index("demo")) or (.title | test("DEMO-|Initech CRM"; "i"))) | .number')

CLOSED_COUNT=0
if [[ -n "$DEMO_ISSUES" ]]; then
  for num in $DEMO_ISSUES; do
    if [[ "$DRY_RUN" == "true" ]]; then
      echo "  [dry-run] Would close GitHub issue #${num}"
    else
      gh issue close "$num" --comment "Closed by scripts/demo_reset.sh (restoring pre-demo state)." >/dev/null
      echo "  Closed GitHub issue #${num}"
    fi
    CLOSED_COUNT=$((CLOSED_COUNT + 1))
  done
else
  echo "  No open demo GitHub issues to close."
fi

# 2. Restore repository data paths via PR if needed
BRANCH="demo/reset-$(date -u +%H%M%S)"
if [[ "$DRY_RUN" == "false" ]]; then
  git checkout -b "$BRANCH" origin/main --quiet
fi

# Remove injected DEMO-/demo- files and restore baseline paths
if [[ "$DRY_RUN" == "true" ]]; then
  DIFF_FILES=$(git diff --name-only origin/main "${BASELINE_TAG}" -- issues/ deploys/recent.json contracts/ reports/ || true)
  if [[ -z "$DIFF_FILES" ]]; then
    echo "  [dry-run] Repo data already matches ${BASELINE_TAG} (idempotent)."
  else
    echo "  [dry-run] Would restore:"
    echo "$DIFF_FILES" | sed 's/^/    - /'
  fi
  echo "==> Dry run complete."
  exit 0
fi

# Clean any extra files in issues/, contracts/, reports/ not in baseline
rm -rf issues contracts reports
git checkout "${BASELINE_TAG}" -- issues/ deploys/recent.json contracts/ reports/

if git diff --quiet && [[ -z "$(git status --porcelain)" ]]; then
  echo "  Repo data already matches ${BASELINE_TAG} (idempotent — no PR needed)."
  git checkout - --quiet 2>/dev/null || true
  git branch -D "$BRANCH" --quiet 2>/dev/null || true
  echo "==> Demo reset complete (${CLOSED_COUNT} issue(s) closed)."
  exit 0
fi

python3 scripts/validate_data.py
git add -A issues/ deploys/recent.json contracts/ reports/
git commit -m "chore(demo): reset repo state to ${BASELINE_TAG}" --quiet
git push -u origin "$BRANCH" --quiet

PR_URL=$(gh pr create \
  --title "chore(demo): reset repo state to ${BASELINE_TAG}" \
  --body "Automated reset to \`${BASELINE_TAG}\` by \`scripts/demo_reset.sh\`." | tail -n 1)
echo "  Opened reset PR: ${PR_URL}"

sleep 3
gh pr checks "$PR_URL" --watch
gh pr merge "$PR_URL" --squash --delete-branch

echo "==> Demo reset complete! Restored to ${BASELINE_TAG}, closed ${CLOSED_COUNT} issue(s)."
