"""Heuristic triage: the no-API fallback. Same tools as the LLM, judgment replaced by explicit rules.

It is deliberately conservative: it never claims a cause the deterministic tools do not support,
and every quote it emits is cut verbatim from the source file.
"""

from __future__ import annotations

import re

from . import tools as T
from .loader import Repo, deploy_ref, ts

# Differential diagnosis: (symptom regex in the issue, hypothesis it rules out, why).
DIFFERENTIALS = [
    (r"NullPointerException(?![\s\S]*Timeout)", "DB connection pool exhaustion",
     "No TimeoutException; the stack trace is a deterministic NullPointerException in our code."),
    (r"NullPointerException", "Upstream payment-provider outage",
     "Failure is an exception inside our code, not an upstream error or timeout."),
    (r"tenant-specific|[Oo]ther customers do not appear affected", "Upstream provider outage",
     "Other tenants are fine; an upstream outage would not be tenant-specific."),
    (r"iOS and Android both", "Client app regression",
     "iOS and Android are both affected and server-side latency rose: not a single client build."),
]


def triage(repo: Repo) -> tuple[list[dict], str]:
    drafts = {iid: _assess(repo, issue) for iid, issue in repo.issues.items()}
    _link(repo, drafts)
    incidents = [_finalize(repo, d) for d in drafts.values()]
    return incidents, headline(incidents, repo)


# ---------------------------------------------------------------- per-issue assessment

def _assess(repo: Repo, issue: dict) -> dict:
    iid = issue["id"]
    if T.looks_like_feature_request(issue):
        return {"issue": issue, "not_incident": True}
    near = T.deploys_near(repo, iid)
    weight = {"changed files appear in the stack trace": 3}
    scored = []
    for d in near["deploys"]:
        if d["ruled_out"] or not d["relevance"]:
            continue
        score = sum(weight.get(r, 3 if r.startswith("names ") else 1) for r in d["relevance"])
        scored.append((score, d))
    cause = max(scored, key=lambda s: s[0])[1] if scored else None
    best = T.match_runbooks(repo, iid)["ranked"][0]
    return {
        "issue": issue, "not_incident": False, "near": near, "cause": cause,
        "runbook": best["path"] if best["score"] >= 3 else None,
        "links": set(),
    }


def _feature_keys(summary: str) -> set[str]:
    """Feature names a deploy introduces or toggles: 'guest-checkout', 'Add guest checkout support'."""
    keys = {k.replace("-", " ").lower() for k in re.findall(r"'([\w-]+)'", summary)}
    if m := re.match(r"(?:Add|Enable|Introduce)\s+(.+?)\s+support", summary, re.I):
        keys.add(m[1].lower())
    return keys


def _link(repo: Repo, drafts: dict) -> None:
    """Two incidents share a root cause when their causal deploys touch the same feature."""
    with_cause = [d for d in drafts.values() if not d["not_incident"] and d["cause"]]
    for a in with_cause:
        for b in with_cause:
            if a is not b and _feature_keys(a["cause"]["summary"]) & _feature_keys(b["cause"]["summary"]):
                a["links"].add(b["issue"]["id"])
                a["runbook"] = a["runbook"] or b["runbook"]
                a["feature"] = sorted(_feature_keys(a["cause"]["summary"]) & _feature_keys(b["cause"]["summary"]))[0]


# ---------------------------------------------------------------- assembling the incident

def _finalize(repo: Repo, d: dict) -> dict:
    issue = d["issue"]
    base = {"id": issue["id"], "title": issue["title"], "opened_at": issue["opened_at"]}
    if d["not_incident"]:
        return base | {
            "classification": "not_incident", "severity": None, "confidence": 0.9, "cluster": "backlog",
            "linked_to": [], "assignee_suggestion": "platform team backlog", "suspected_cause": None,
            "runbook": None,
            "recommended_actions": [_act("triage", "Relabel as 'enhancement', remove from the incident queue and route "
                                         "to backlog grooming.", "product owner", "none", False)],
            "do_not": ["Do not page anyone: nothing is broken."],
            "evidence": [_issue_quote(issue, r"[Pp]ropos|[Ww]ould (also )?want|[Aa]dd support")],
            "ruled_out": [],
        }

    cause, near, rb_path = d["cause"], d["near"], d["runbook"]
    rb_text = repo.runbooks.get(rb_path, "")
    deploy = repo.deploy(cause["ref"]) if cause else None
    frames = T.stack_frames(issue)
    partial = bool(cause and cause["position"] == "between_onset_and_report")
    text = f"{issue['title']} {issue['body']}"
    tenant_scoped = bool(re.search(r"tenant-specific|other customers do not appear affected", text, re.I))

    severity = ("P1" if tenant_scoped else
                "P0" if frames and re.search(r"error rate|exception", text, re.I) else "P2")
    confidence = (0.55 if partial else
                  0.9 if cause and "changed files appear in the stack trace" in cause["relevance"] else
                  0.85 if cause else 0.75 if rb_path else 0.4)

    evidence = [_issue_quote(issue, r"\bat \w[\w.]+\(\w+\.java:\d+\)" if frames else
                             (re.escape(near["onset_evidence"]) if near["onset_evidence"] else r"."))]
    if cause:
        evidence.append({"source": f"deploys/recent.json#{cause['ref']}", "quote": cause["summary"]})
    if rb_path and (q := _runbook_quote(rb_text, frames, deploy)):
        evidence.append({"source": rb_path, "quote": q})

    ruled_out, do_not = [], []
    for other in near["deploys"]:
        if other is cause:
            continue
        if other["ruled_out"]:
            ruled_out.append({"hypothesis": f"{other['ref']}", "why": other["ruled_out_reason"]})
        elif not other["relevance"]:
            files = ", ".join(other["files_changed"])
            ruled_out.append({"hypothesis": f"{other['ref']} ({other['deployed_at'][11:16]})",
                              "why": f"Only changed {files}; nothing ties it to this failure."})
            do_not.append(f"Do not roll back {other['ref']}: it only changed {files}.")
    for pattern, hypothesis, why in DIFFERENTIALS:
        if re.search(pattern, issue["body"]) and hypothesis not in {r["hypothesis"] for r in ruled_out}:
            ruled_out.append({"hypothesis": hypothesis, "why": why})
    do_not += [_plain(re.sub(r"^-\s*Don['’]t\s+", "Do not ", line.strip()))
               for line in T.runbook_section(rb_text, "Don").splitlines() if re.match(r"-\s*Don['’]t", line.strip())]

    if deploy and "security" in deploy["summary"].lower():
        do_not.append(f"Do not revert {deploy['service']} {deploy['version']} silently: it was a security-driven change.")
    oncall = (re.search(r"#[\w-]+oncall", rb_text) or [None])[0]
    owner = oncall or (f"{deploy['service']} on-call" if deploy else
                       f"{rb_path.split('/')[-1].split('-')[0]} on-call" if rb_path else "on-call")
    actions = _actions(repo, issue, cause, deploy, rb_text, owner, partial, d["links"])
    feature = d.get("feature")
    return base | {
        "classification": "incident", "severity": severity, "confidence": confidence,
        "cluster": (feature.replace(" ", "-") if feature else
                    rb_path.split("/")[-1].removesuffix(".md") if rb_path else issue["id"].lower()),
        "linked_to": sorted(d["links"]),
        "assignee_suggestion": f"CSM + {owner}" if tenant_scoped else owner,
        "suspected_cause": _cause(repo, issue, cause, deploy, rb_path, rb_text, near, partial, d["links"]),
        "runbook": {"path": rb_path, "section": _rb_section(rb_text, frames, partial, tenant_scoped)} if rb_path else None,
        "recommended_actions": actions, "do_not": do_not, "evidence": evidence, "ruled_out": ruled_out,
    }


def _cause(repo, issue, cause, deploy, rb_path, rb_text, near, partial, links) -> dict | None:
    if not cause and not rb_path:
        return None
    if not cause:
        root = T.runbook_section(rb_text, "Root cause")
        first = re.sub(r"[`*]", "", root.split("\n")[0]).strip()
        return {"deploy": None, "delta_minutes": None,
                "summary": f"No deploy precedes the symptoms. Matches runbook '{rb_text.splitlines()[0].lstrip('# ')}': {first}"}
    ref = {k: deploy[k] for k in ("service", "version", "commit", "deployed_at", "last_known_good", "rollback_available")}
    if partial:
        summary = (f"{cause['ref']} ({cause['summary']}) is the closest suspect and is named in {rb_path}, but symptoms "
                   f"began around {near['onset'][:16].replace('T', ' ')} ('{near['onset_evidence']}'), before the "
                   f"deploy at {deploy['deployed_at'][:16].replace('T', ' ')}. Partial match: verify before acting.")
    elif "changed files appear in the stack trace" in cause["relevance"]:
        summary = (f"{cause['ref']} ('{cause['summary']}') shipped {cause['delta_minutes']} min before the failure and "
                   f"changed {', '.join(deploy['files_changed'])}; the stack trace frames "
                   f"({', '.join(T.stack_frames(issue))}) are in those files.")
    else:
        summary = (f"{cause['delta_minutes']} min before symptoms began, {cause['ref']} shipped: '{cause['summary']}'.")
    if links:
        summary += f" Same root cause as {', '.join(sorted(links))}: one fix, wider blast radius."
    return {"deploy": ref, "delta_minutes": None if partial else cause["delta_minutes"], "summary": summary}


def _actions(repo, issue, cause, deploy, rb_text, owner, partial, links) -> list[dict]:
    acts = []
    check = T.runbook_section(rb_text, "First check")
    if partial and check:
        acts.append(_act("investigate", _plain(check.split("\n")[0]), owner, "none", True))
    if not cause and (fix := T.runbook_section(rb_text, "The fix")):
        steps = [_plain(re.sub(r"^\d+\.\s*", "", s)) for s in fix.splitlines() if re.match(r"\d+\.", s.strip())]
        for kind, step in zip(("investigate", "mitigate", "fix"), steps):
            acts.append(_act(kind, step, owner, "medium" if kind == "fix" else "low" if kind == "mitigate" else "none", True))
    if deploy and deploy["rollback_available"]:
        acts.append(_act("mitigate", f"Roll back {deploy['service']} to {deploy['last_known_good']}"
                         + (f", undoing \"{deploy['summary']}\"" if "flag" in deploy["summary"].lower() else "") + ".",
                         owner, "medium" if partial else "low", True))
    if frames := T.stack_frames(issue):
        if known := _sentence_with(rb_text, frames[0].split(":")[0]):
            hotfix = re.search(r"[Tt]he hotfix is ([^.]+)", rb_text)
            acts.append(_act("fix", _plain(f"Hotfix per runbook: {hotfix[1] if hotfix else known}. Add a regression test."),
                             deploy["deployed_by"] if deploy else owner, "low", True))
    if deploy and "security" in deploy["summary"].lower():
        acts.append(_act("communicate", f"{deploy['service']} {deploy['version']} was a security-driven change: "
                         "get security sign-off before reverting it.", f"{deploy['deployed_by']} + security", "none", True))
    if links:
        acts.append(_act("communicate", f"Merge with {', '.join(sorted(links))}: one incident channel, one status entry.",
                         "incident commander", "none", False))
    if dl := T.deadline(issue):
        acts.append(_act("communicate", f"Brief stakeholders before {dl['at'][11:16]} UTC ({dl['label']}): cause, "
                         "mitigation, ETA.", "CSM", "none", True))
    return acts


# ---------------------------------------------------------------- helpers

def _act(kind, action, owner, risk, human) -> dict:
    return {"type": kind, "action": action, "owner": owner, "risk": risk, "requires_human": human}


def _plain(text: str) -> str:
    return re.sub(r"[`*]", "", text).strip()


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _sentence_with(text: str, needle: str) -> str | None:
    return next((s for s in _sentences(text) if needle.lower() in s.lower()), None)


def _issue_quote(issue: dict, pattern: str) -> dict:
    lines = [s for s in _sentences(issue["body"]) if re.search(pattern, s)] or _sentences(issue["body"])
    return {"source": f"issues/{issue['id']}.json", "quote": lines[0]}


def _runbook_quote(rb_text: str, frames: list[str], deploy: dict | None) -> str | None:
    for needle in [f.split(":")[0] for f in frames] + ([deploy["service"]] if deploy else []):
        if s := _sentence_with(rb_text, needle):
            return _plain(s)
    root = T.runbook_section(rb_text, "Root cause")
    return _plain(_sentences(root)[0]) if root else None


def _rb_section(rb_text: str, frames: list[str], partial: bool, tenant_scoped: bool) -> str:
    if tenant_scoped and "Severity guide" in rb_text:
        return "Severity guide: one tenant affected -> P1, page CSM and on-call"
    if partial:
        return "First check, then 'Our problem fix'"
    if frames:
        return "First checks: recent deploys, known NPE"
    return "The fix" if "The fix" in rb_text else "Symptoms"


def headline(incidents: list[dict], repo: Repo) -> str:
    """One line for on-call: worst incident, what it is linked to, and the next move if a deadline looms."""
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, None: 9}
    live = sorted((i for i in incidents if i["classification"] == "incident"), key=lambda i: order[i["severity"]])
    if not live:
        return "No open incidents."
    by_id = {i["id"]: i for i in live}

    def suspect(inc: dict) -> str:
        d = (inc["suspected_cause"] or {}).get("deploy")
        return f" ({d['service']} {d['version']})" if d else ""

    top = live[0]
    line = f"{top['severity']} {top['id']}: {top['title']}{suspect(top)}"
    for other in (by_id[o] for o in top["linked_to"] if o in by_id):
        line += f"; same root cause now hits {other['id']}{suspect(other)}"
    urgent = next((i for i in live if T.deadline(repo.issues[i["id"]])), None)
    if urgent and (d := (urgent["suspected_cause"] or {}).get("deploy")) and d["rollback_available"]:
        line += (f". Before {T.deadline(repo.issues[urgent['id']])['at'][11:16]} UTC: "
                 f"roll back {d['service']} to {d['last_known_good']}")
    return line + "."
