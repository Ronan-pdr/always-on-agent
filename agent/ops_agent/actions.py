"""Side effects, behind one gate.

The agent can do exactly two things to the world: annotate issue files and open compliance
GitHub issues. Both are dry-run unless --act (and --gh for GitHub). Recommended actions with
requires_human=true (rollbacks, flag flips, config changes) have no executor at all: they are
logged as needs_human and that is the end of it.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

AUTHOR = "ops-agent"


def run_actions(report: dict, root: Path, now: str, act: bool, gh: bool) -> list[dict]:
    log: list[dict] = []

    def record(kind: str, target: str, status: str, detail: str) -> None:
        log.append({"at": now, "kind": kind, "target": target, "status": status, "detail": detail})

    for inc in report["incidents"]:
        detail = _issue_detail(inc)
        status = _annotate_issue(root, inc, now) if act else "proposed"
        record("issue_update", inc["id"], status, detail)
        for a in inc["recommended_actions"]:
            if a["requires_human"] and a["type"] == "mitigate":
                record("remediation", inc["id"], "needs_human", a["action"])

    for c in report["compliance"]:
        if c["status"] == "compliant":
            continue
        title, body = _compliance_issue(c)
        status, note = _gh_issue(root, title, body) if act and gh else ("proposed", "one issue per contract")
        record("github_issue", title, status, note)
    return log


def _issue_detail(inc: dict) -> str:
    if inc["classification"] == "not_incident":
        return "relabel enhancement, no severity"
    links = f", link {', '.join(inc['linked_to'])}" if inc["linked_to"] else ""
    return f"severity={inc['severity']}{links}, triage comment"


def _annotate_issue(root: Path, inc: dict, now: str) -> str:
    path = root / "issues" / f"{inc['id']}.json"
    issue = json.loads(path.read_text())
    issue["severity"] = inc["severity"]
    extra = ["enhancement"] if inc["classification"] == "not_incident" else ["incident", f"cluster:{inc['cluster']}"]
    issue["labels"] = sorted(set(issue.get("labels", [])) | set(extra) | {"triaged-by-agent"})
    cause = (inc["suspected_cause"] or {}).get("summary", "No cause identified.")
    first = next((a["action"] for a in inc["recommended_actions"]), "")
    body = (f"[{inc['severity'] or 'not an incident'} · confidence {inc['confidence']:.2f}] {cause}"
            + (f" Linked: {', '.join(inc['linked_to'])}." if inc["linked_to"] else "")
            + f" Next: {first}")
    # Idempotent: one agent comment per issue, replaced on each run.
    issue["comments"] = [c for c in issue.get("comments", []) if c.get("author") != AUTHOR]
    issue["comments"].append({"author": AUTHOR, "at": now, "body": body})
    path.write_text(json.dumps(issue, indent=2, ensure_ascii=False) + "\n")
    return "executed"


def _compliance_issue(c: dict) -> tuple[str, str]:
    name = c["contract"].rsplit("/", 1)[-1].removesuffix(".md")
    v = [f for f in c["findings"] if f["status"] == "violation"]
    w = [f for f in c["findings"] if f["status"] == "warning"]
    title = f"compliance: {name} ({len(v)} violations" + (f", {len(w)} warnings)" if w else ")")
    rows = "\n".join(f"| {f['rule']} | {f['status']} | {f['clause']} | {f['quote']} | {f['remediation'] or ''} |"
                     for f in v + w)
    body = (f"Contract `{c['contract']}` ({c['vendor']}) breaks `compliance-policy.md`.\n\n"
            "| Rule | Status | Clause | Quote | Remediation |\n|---|---|---|---|---|\n" + rows
            + "\n\n_Opened by the always-on ops agent. Needs legal/procurement review._")
    return title, body


def _gh_issue(root: Path, title: str, body: str) -> tuple[str, str]:
    """Create the GitHub issue unless an open one with the same title exists."""
    try:
        found = subprocess.run(["gh", "issue", "list", "--state", "open", "--search", f"{title} in:title",
                                "--json", "number,title"], cwd=root, capture_output=True, text=True, check=True)
        existing = [i for i in json.loads(found.stdout or "[]") if i["title"] == title]
        if existing:
            return "skipped", f"already open as #{existing[0]['number']}"
        made = subprocess.run(["gh", "issue", "create", "--title", title, "--body", body],
                              cwd=root, capture_output=True, text=True, check=True)
        return "executed", made.stdout.strip()
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        return "failed", str(getattr(exc, "stderr", "") or exc).strip()[:200]
