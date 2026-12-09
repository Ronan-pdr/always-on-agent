#!/usr/bin/env python3
"""Deterministic evaluation suite for both Always-On Ops Agent routines (#13).

Compares:
  1. Triaged incidents in `issues/*.json` against `tests/expected/triage.json`
  2. Latest compliance report `reports/*-compliance-drift.md` against `tests/expected/compliance.json`

Stdlib only. Prints a clear scorecard and exits 1 with a readable diff on any mismatch.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def eval_triage(issues_dir: pathlib.Path, expected_path: pathlib.Path) -> tuple[int, int, list[str]]:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    passed = 0
    total = 0
    diffs: list[str] = []

    for inc_id, exp in expected.items():
        inc_path = issues_dir / f"{inc_id}.json"
        if not inc_path.exists():
            total += 1
            diffs.append(f"[triage] {inc_id}: missing file {inc_path}")
            continue

        inc = json.loads(inc_path.read_text(encoding="utf-8"))
        labels = inc.get("labels") or []
        comments = inc.get("comments") or []
        agent_comments = [c for c in comments if c.get("author") == "ops-agent"]
        comment_text = "\n".join(c.get("body", "") for c in agent_comments)

        # 1. ops-agent comment present
        total += 1
        if agent_comments:
            passed += 1
        else:
            diffs.append(f"[triage] {inc_id}.ops_agent_comment: expected >=1 comment from 'ops-agent', got 0")

        # 2. is_incident
        total += 1
        actual_is_incident = "not-an-incident" not in labels
        if actual_is_incident == exp["is_incident"]:
            passed += 1
        else:
            diffs.append(
                f"[triage] {inc_id}.is_incident: expected {exp['is_incident']!r}, got {actual_is_incident!r}"
            )

        # 3. severity
        total += 1
        if inc.get("severity") == exp["severity"]:
            passed += 1
        else:
            diffs.append(
                f"[triage] {inc_id}.severity: expected {exp['severity']!r}, got {inc.get('severity')!r}"
            )

        # 4. assignee
        total += 1
        if inc.get("assignee") == exp["assignee"]:
            passed += 1
        else:
            diffs.append(
                f"[triage] {inc_id}.assignee: expected {exp['assignee']!r}, got {inc.get('assignee')!r}"
            )

        # 5. root_cause_deploy (if expected, must appear in ops-agent comment)
        if exp["root_cause_deploy"] is not None:
            total += 1
            svc, ver = exp["root_cause_deploy"].split("@", 1)
            if svc in comment_text and ver in comment_text:
                passed += 1
            else:
                diffs.append(
                    f"[triage] {inc_id}.root_cause_deploy: expected '{svc}' and '{ver}' in ops-agent comment"
                )

        # 6. linked_incidents
        for linked in exp.get("linked_incidents", []):
            total += 1
            if f"related:{linked}" in labels or linked in comment_text:
                passed += 1
            else:
                diffs.append(
                    f"[triage] {inc_id}.linked_incidents: expected link to '{linked}' in labels or comment"
                )

    return passed, total, diffs


def parse_compliance_matrix(report_path: pathlib.Path) -> dict[str, dict[str, str]]:
    """Return {vendor: {rule_prefix: status}} from the report's ## Matrix table."""
    md = report_path.read_text(encoding="utf-8")
    vendors: list[str] = []
    matrix: dict[str, dict[str, str]] = {}
    in_matrix = False

    for raw in md.splitlines():
        line = raw.strip()
        if line.startswith("## Matrix"):
            in_matrix = True
            continue
        if in_matrix and line.startswith("## "):
            break
        if not in_matrix or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells or all(set(c) <= {"-", ":"} for c in cells):
            continue
        if cells[0].lower() == "rule":
            vendors = cells[1:]
            for v in vendors:
                matrix[v] = {}
            continue
        if cells[0].startswith("**Violations"):
            continue
        if vendors and len(cells) >= len(vendors) + 1:
            rule_name = cells[0]
            for idx, v in enumerate(vendors):
                cell = cells[idx + 1]
                if "✅" in cell:
                    verdict = "compliant"
                elif "❌" in cell:
                    verdict = "violation"
                elif "⚠" in cell:
                    verdict = "watch"
                elif "⚖" in cell:
                    verdict = "legal"
                else:
                    verdict = "unknown"
                matrix[v][rule_name] = verdict
    return matrix


def eval_compliance(report_path: pathlib.Path, expected_path: pathlib.Path) -> tuple[int, int, list[str]]:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    actual = parse_compliance_matrix(report_path)
    passed = 0
    total = 0
    diffs: list[str] = []

    for vendor, rules in expected.items():
        vendor_actual = actual.get(vendor)
        if vendor_actual is None:
            total += len(rules)
            diffs.append(f"[compliance] vendor '{vendor}': missing from matrix in {report_path.name}")
            continue
        for rule_key, exp_verdict in rules.items():
            total += 1
            matched = [v for k, v in vendor_actual.items() if k.lower().startswith(rule_key.lower())]
            if not matched:
                diffs.append(f"[compliance] {vendor} × '{rule_key}': rule row missing")
                continue
            got = matched[0]
            if got == exp_verdict:
                passed += 1
            else:
                diffs.append(
                    f"[compliance] {vendor} × '{rule_key}': expected {exp_verdict!r}, got {got!r}"
                )

    return passed, total, diffs


def main() -> int:
    parser = argparse.ArgumentParser(description="Run golden evaluations for both ops-agent routines.")
    parser.add_argument("--issues-dir", type=pathlib.Path, default=ROOT / "issues")
    parser.add_argument("--compliance-report", type=pathlib.Path, default=None)
    args = parser.parse_args()

    t_pass, t_total, t_diffs = eval_triage(
        args.issues_dir, ROOT / "tests" / "expected" / "triage.json"
    )

    if args.compliance_report is not None:
        report = args.compliance_report
    else:
        reports = sorted((ROOT / "reports").glob("*-compliance-drift.md"))
        if not reports:
            print("FAIL: no compliance drift report found in reports/", file=sys.stderr)
            return 1
        report = reports[-1]

    c_pass, c_total, c_diffs = eval_compliance(
        report, ROOT / "tests" / "expected" / "compliance.json"
    )

    total_pass = t_pass + c_pass
    total_checks = t_total + c_total
    all_diffs = t_diffs + c_diffs

    print(f"Triage eval:     {t_pass}/{t_total} checks passed")
    print(f"Compliance eval: {c_pass}/{c_total} checks passed (report: {report.name})")
    print(f"TOTAL SCORE:     {total_pass}/{total_checks} ({(100.0 * total_pass / max(1, total_checks)):.1f}%)")

    if all_diffs:
        print("\nMismatches:")
        for d in all_diffs:
            print(f"  - {d}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
