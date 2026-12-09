#!/usr/bin/env python3
"""Validate the synthetic data files (issues/*.json, deploys/recent.json).

Stdlib only so it runs anywhere (CI, cloud routines, laptops).
Exit code 1 and one line per problem when something is wrong.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEVERITIES = {None, "P0", "P1", "P2", "P3"}
INCIDENT_KEYS = {"id", "title", "status", "severity", "labels", "assignee",
                 "opened_at", "reporter", "body", "comments"}
COMMENT_KEYS = {"author", "created_at", "body"}
DEPLOY_KEYS = {"service", "version", "deployed_at", "deployed_by", "commit",
               "summary", "files_changed", "rollback_available", "last_known_good"}


def load(path, errors):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        errors.append(f"{path.relative_to(ROOT)}: invalid JSON ({e})")
        return None


def check_incident(path, errors):
    d = load(path, errors)
    if d is None:
        return
    rel = path.relative_to(ROOT)
    missing = INCIDENT_KEYS - d.keys()
    if missing:
        errors.append(f"{rel}: missing keys {sorted(missing)}")
    if d.get("id") != path.stem:
        errors.append(f"{rel}: id {d.get('id')!r} does not match file name")
    if d.get("severity") not in SEVERITIES:
        errors.append(f"{rel}: severity {d.get('severity')!r} not in P0-P3/null")
    if not isinstance(d.get("labels"), list):
        errors.append(f"{rel}: labels must be a list")
    for i, c in enumerate(d.get("comments") or []):
        if COMMENT_KEYS - c.keys():
            errors.append(f"{rel}: comment {i} missing {sorted(COMMENT_KEYS - c.keys())}")


def check_deploys(path, errors):
    d = load(path, errors)
    if d is None:
        return
    for i, dep in enumerate(d.get("deploys", [])):
        if DEPLOY_KEYS - dep.keys():
            errors.append(f"deploys/recent.json: deploy {i} missing {sorted(DEPLOY_KEYS - dep.keys())}")


def main():
    errors = []
    incidents = sorted((ROOT / "issues").glob("*.json"))
    for p in incidents:
        check_incident(p, errors)
    check_deploys(ROOT / "deploys" / "recent.json", errors)
    for e in errors:
        print(e)
    print(f"{len(incidents)} incidents checked, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
