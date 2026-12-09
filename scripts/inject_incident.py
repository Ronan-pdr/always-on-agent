#!/usr/bin/env python3
"""Live incident & contract injector for the Always-On Ops Agent demo (#26).

Usage:
    python3 scripts/inject_incident.py p0-eu-outage [--dry-run]
    python3 scripts/inject_incident.py contract-change [--dry-run]
    python3 scripts/inject_incident.py p2-noise [--dry-run]

Stdlib + git/gh only. All injected artifacts carry the `demo` label and
`DEMO-` / `demo-` prefix so `scripts/demo_reset.sh` (#25) can restore the
pre-demo state cleanly.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCENARIOS = ("p0-eu-outage", "contract-change", "p2-noise")


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=check)


def inject_p0_eu_outage(now: datetime) -> list[pathlib.Path]:
    deploys_path = ROOT / "deploys" / "recent.json"
    data = json.loads(deploys_path.read_text(encoding="utf-8"))
    deploys = [d for d in data.get("deploys", []) if d.get("commit") not in {"d3m0p01", "d3m0rh1"}]

    deploys.insert(0, {
        "service": "db-proxy",
        "version": "v2.3.0",
        "deployed_at": iso_utc(now - timedelta(minutes=2)),
        "deployed_by": "elena.rossi@bts-synthetic.example",
        "commit": "d3m0p01",
        "summary": "Tune EU checkout connection pool max_idle and timeout (DEMO)",
        "files_changed": [
            "proxy/pool/ConnectionPool.go",
            "config/eu-west-2-checkout.yaml",
        ],
        "rollback_available": True,
        "last_known_good": "v2.2.9",
    })
    deploys.insert(1, {
        "service": "marketing-site",
        "version": "v5.1.0",
        "deployed_at": iso_utc(now - timedelta(minutes=4)),
        "deployed_by": "ci-bot@bts-synthetic.example",
        "commit": "d3m0rh1",
        "summary": "Minor: update EU holiday banner copy (DEMO)",
        "files_changed": ["web/banners/eu-home.tsx"],
        "rollback_available": True,
        "last_known_good": "v5.0.9",
    })
    data["deploys"] = deploys
    deploys_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    issue_path = ROOT / "issues" / "DEMO-001.json"
    incident = {
        "id": "DEMO-001",
        "title": "EU checkout returning 503 Service Unavailable for all EU customers",
        "status": "open",
        "severity": None,
        "labels": ["demo"],
        "assignee": None,
        "opened_at": iso_utc(now),
        "reporter": "monitoring-alerts@bts-synthetic.example",
        "body": (
            "100% of /checkout requests in eu-west-2 and eu-central-1 started returning HTTP 503 "
            "2 minutes ago. Error logs from db-proxy:\n\n"
            "ERROR proxy/pool/ConnectionPool.go:88 — exhausted checkout-db pool (active=0, max_idle=0, timeout=50ms)\n"
            "Impact: all EU customers blocked from completing purchases (~3,800 active carts)."
        ),
        "comments": [],
    }
    issue_path.write_text(json.dumps(incident, indent=2) + "\n", encoding="utf-8")
    return [deploys_path, issue_path]


def inject_p2_noise(now: datetime) -> list[pathlib.Path]:
    issue_path = ROOT / "issues" / "DEMO-002.json"
    incident = {
        "id": "DEMO-002",
        "title": "Intermittent slow CSV export on internal admin analytics page",
        "status": "open",
        "severity": None,
        "labels": ["demo"],
        "assignee": None,
        "opened_at": iso_utc(now),
        "reporter": "alex.moreau@bts-synthetic.example",
        "body": (
            "Exporting the monthly finance CSV from /admin/reports takes ~18s instead of ~6s "
            "when downloading >50k rows. The export still succeeds and no customer-facing "
            "endpoints are affected."
        ),
        "comments": [],
    }
    issue_path.write_text(json.dumps(incident, indent=2) + "\n", encoding="utf-8")
    return [issue_path]


def inject_contract_change() -> list[pathlib.Path]:
    src = ROOT / "scripts" / "scenarios" / "demo-initech-crm.md"
    dst = ROOT / "contracts" / "demo-initech-crm.md"
    shutil.copyfile(src, dst)
    return [dst]


def validate() -> None:
    res = run([sys.executable, str(ROOT / "scripts" / "validate_data.py")], check=False)
    if res.returncode != 0:
        print(res.stdout, res.stderr, file=sys.stderr)
        raise SystemExit("Validation failed; aborting injection.")


def ensure_demo_label() -> None:
    run(["gh", "label", "create", "demo", "--color", "5319e7",
         "--description", "Demo scenario artifact (cleaned by demo_reset.sh)"], check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Inject a live demo scenario onto main.")
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--dry-run", action="store_true",
                        help="Apply locally and validate without committing or pushing.")
    args = parser.parse_args()

    t0 = time.monotonic()
    now = datetime.now(timezone.utc)
    branch = f"demo/{args.scenario}-{now.strftime('%H%M%S')}"

    if not args.dry_run:
        run(["git", "fetch", "origin"])
        run(["git", "checkout", "-b", branch, "origin/main"])

    if args.scenario == "p0-eu-outage":
        touched = inject_p0_eu_outage(now)
    elif args.scenario == "p2-noise":
        touched = inject_p2_noise(now)
    else:
        touched = inject_contract_change()

    validate()

    if args.dry_run:
        print(f"[DRY RUN] Scenario '{args.scenario}' applied & validated at {iso_utc(now)}")
        for p in touched:
            print(f"  - {p.relative_to(ROOT)}")
        return 0

    ensure_demo_label()
    rel_paths = [str(p.relative_to(ROOT)) for p in touched]
    run(["git", "add", *rel_paths])
    run(["git", "commit", "-m", f"demo({args.scenario}): inject live scenario at {iso_utc(now)}"])
    run(["git", "push", "-u", "origin", branch])

    pr = run([
        "gh", "pr", "create",
        "--title", f"demo({args.scenario}): inject live scenario",
        "--body", f"Live demo injection (`{args.scenario}`) at `{iso_utc(now)}`.",
        "--label", "demo",
    ])
    pr_url = pr.stdout.strip().splitlines()[-1]
    print(f"PR opened: {pr_url}")

    # Wait briefly for CI to register, then watch and squash-merge
    time.sleep(3)
    run(["gh", "pr", "checks", pr_url, "--watch"])
    run(["gh", "pr", "merge", pr_url, "--squash", "--delete-branch"])

    elapsed = time.monotonic() - t0
    print(f"INJECTED_AT={iso_utc(datetime.now(timezone.utc))}")
    print(f"Scenario '{args.scenario}' merged to main in {elapsed:.1f}s — watch the War-Room Dashboard!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
