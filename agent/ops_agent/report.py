"""Assemble the report around the triage + compliance results, and render the on-call briefing."""

from __future__ import annotations

from . import tools as T
from .loader import Repo

SEVERITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, None: 9}


def sort_incidents(incidents: list[dict]) -> list[dict]:
    return sorted(incidents, key=lambda i: (SEVERITY_ORDER[i["severity"]], i["opened_at"]))


def summary(repo: Repo, incidents: list[dict], compliance: list[dict], headline: str) -> dict:
    counts = {s: 0 for s in ("P0", "P1", "P2", "P3")} | {"not_incident": 0}
    for i in incidents:
        counts[i["severity"] or "not_incident"] += 1
    deadlines = sorted(filter(None, (T.deadline(repo.issues[i["id"]]) for i in incidents
                                     if i["classification"] == "incident")), key=lambda d: d["at"])
    findings = [f for c in compliance for f in c["findings"]]
    return {
        "headline": headline,
        "counts": counts,
        "incidents_open": sum(1 for i in repo.issues.values() if i.get("status") == "open"),
        "root_causes": len({i["cluster"] for i in incidents if i["classification"] == "incident"}),
        "compliance": {
            "contracts": len(compliance),
            "violations": sum(f["status"] == "violation" for f in findings),
            "warnings": sum(f["status"] == "warning" for f in findings),
            "compliant": sum(c["status"] == "compliant" for c in compliance),
        },
        "deadline": deadlines[0] if deadlines else None,
    }


def briefing(report: dict) -> str:
    run, s = report["run"], report["summary"]
    ch = run.get("changes") or {}
    lines = [
        f"# On-call briefing · {run['as_of'][:16].replace('T', ' ')} UTC",
        "",
        f"> {s['headline']}",
        "",
    ]
    if s["deadline"]:
        lines.append(f"**Deadline:** {s['deadline']['at'][11:16]} UTC, {s['deadline']['label']}")
    counts = ", ".join(f"{k} {v}" for k, v in s["counts"].items() if v)
    lines += [
        f"**Open:** {counts} · **Root causes:** {s['root_causes']} · "
        f"**Compliance:** {s['compliance']['violations']} violations, {s['compliance']['warnings']} warnings",
        f"**Since last run:** {_changes(ch)}",
        f"<sub>run `{run['id']}` · mode `{run['mode']}`" + (f" (degraded: {', '.join(run['degraded'])})" if run.get("degraded") else "")
        + f" · {run['tool_calls']} tool calls · {run['duration_s']}s</sub>",
        "", "## Incidents", "",
    ]
    for i in report["incidents"]:
        if i["classification"] != "incident":
            continue
        link = f" · linked {', '.join(i['linked_to'])}" if i["linked_to"] else ""
        lines.append(f"### {i['severity']} · {i['id']} · {i['title']}")
        lines.append(f"_confidence {i['confidence']:.2f} · cluster `{i['cluster']}`{link} · owner {i['assignee_suggestion']}_")
        lines.append("")
        if i["suspected_cause"]:
            lines.append(f"**Likely cause.** {i['suspected_cause']['summary']}")
        for a in i["recommended_actions"]:
            gate = " _(needs human)_" if a["requires_human"] else ""
            lines.append(f"- **{a['type']}**: {a['action']} ({a['owner']}, risk {a['risk']}){gate}")
        for d in i["do_not"]:
            lines.append(f"- **do not**: {d.removeprefix('Do not ')}")
        if i["ruled_out"]:
            lines.append("- Ruled out: " + "; ".join(f"{r['hypothesis']} ({r['why']})" for r in i["ruled_out"]))
        ev = i["evidence"][0]
        lines += [f"- Evidence: \"{ev['quote']}\" ({ev['source']})", ""]
    others = [i for i in report["incidents"] if i["classification"] != "incident"]
    if others:
        lines += ["## Not incidents", ""]
        lines += [f"- {i['id']} · {i['title']}: {i['recommended_actions'][0]['action'] if i['recommended_actions'] else ''}"
                  for i in others]
        lines.append("")
    lines += ["## Contract compliance", "", "| Contract | Status | Violations | Warnings |", "|---|---|---|---|"]
    for c in report["compliance"]:
        v = [f["rule"] for f in c["findings"] if f["status"] == "violation"]
        w = [f["rule"] for f in c["findings"] if f["status"] == "warning"]
        lines.append(f"| {c['vendor']} | {c['status']} | {', '.join(v) or '-'} | {', '.join(w) or '-'} |")
    lines += ["", "## Agent actions", ""]
    lines += [f"- `{a['status']}` {a['kind']} → {a['target']}: {a['detail']}" for a in report["actions_log"]]
    lines += ["", "_Guardrail: production changes (rollbacks, flag flips, config) are proposed only; a human executes them._", ""]
    return "\n".join(lines)


def _changes(ch: dict) -> str:
    if not ch:
        return "n/a"
    if ch.get("since_run") is None:
        return "first run (baseline)"
    parts = [f"{len(ch[k])} {k}" + (f" ({', '.join(ch[k])})" if ch[k] else "") for k in ("new", "changed", "removed") if ch[k]]
    return "; ".join(parts) or "no changes"
