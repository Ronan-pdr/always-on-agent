"""Deterministic tools: the facts. Time arithmetic, string matching and lookups never go to the LLM.

Every function returns JSON-serialisable data so the same code backs the LLM's tools and the
heuristic fallback.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import timedelta

from .loader import Repo, deploy_ref, iso, sections, ts

_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "a": 1}
_STOP = set(["the", "and", "for", "with", "that", "this", "from", "have", "has", "are", "was", "were", "not", "but", "our", "their", "they", "them", "into", "over", "than", "then", "when", "what", "which", "while", "about", "after", "before", "other", "others", "only", "also", "just", "been", "being", "does", "done", "each", "more", "most", "some", "such", "very", "will", "would", "could", "should", "data", "service", "services", "users", "user", "customer", "customers", "issue", "issues"])


# ---------------------------------------------------------------- issue facts

def onset(issue: dict) -> tuple[str, str | None]:
    """When symptoms started, if the report says so ('as of 07:25 UTC', 'started 2 days ago')."""
    opened, body = ts(issue["opened_at"]), issue["body"]
    if m := re.search(r"as of (\d{1,2}):(\d{2}) UTC", body):
        return iso(opened.replace(hour=int(m[1]), minute=int(m[2]), second=0)), m[0]
    if m := re.search(r"(\d+|one|two|three|four|five|a) days? ago", body, re.I):
        n = int(m[1]) if m[1].isdigit() else _WORDS[m[1].lower()]
        return iso(opened - timedelta(days=n)), m[0]
    return issue["opened_at"], None


def stack_frames(issue: dict) -> list[str]:
    """'PaymentService.java:142' style frames from a pasted stack trace."""
    return [f"{f}:{n}" for f, n in re.findall(r"\((\w+\.(?:java|py|go|ts|kt|rb)):(\d+)\)", issue["body"])]


def deadline(issue: dict) -> dict | None:
    """'X is on a call with our CSM in 25 minutes' -> an absolute deadline."""
    for sentence in re.split(r"(?<=[.!?])\s+", issue["body"]):
        if m := re.search(r"\bin (\d+) minutes", sentence):
            at = ts(issue["opened_at"]) + timedelta(minutes=int(m[1]))
            return {"at": iso(at.replace(second=0)), "label": sentence[: m.start()].strip(" .")}
    return None


def looks_like_feature_request(issue: dict) -> bool:
    text = f"{issue['title']} {issue['body']}".lower()
    asks = re.search(r"\b(propos\w*|add support|feature request|would (also )?want|we'll need)\b", text)
    broken = re.search(r"\b(error|exception|fail\w*|502|5\d\d|latency|slow|timeout|cannot|can't|down|outage)\b", text)
    return bool(asks) and not broken


def entities(text: str) -> set[str]:
    """Capitalised names (tenants, products) that can tie an issue to a deploy."""
    return {w for w in re.findall(r"\b[A-Z][a-zA-Z]{3,}\b", text)} - {
        "Enable", "Major", "Minor", "Add", "Reduce", "Other", "They", "Stack", "Region", "Affected",
        "Customers", "Customer", "Enterprise", "Load", "Backend", "Auth", "Synthetic", "Currently", "Proposing"}


# ---------------------------------------------------------------- deploy correlation

def deploys_near(repo: Repo, issue_id: str, hours_before: float = 6, hours_after: float = 168) -> dict:
    """Deploys around an issue, with causal ordering made explicit.

    position: before_onset | between_onset_and_report | after_report.
    A deploy after the report cannot have caused it; it is flagged ruled_out (and listed only
    if something ties it to the issue, since it is a tempting false lead).
    """
    issue = repo.issues[issue_id]
    start, phrase = onset(issue)
    t_onset, t_open = ts(start), ts(issue["opened_at"])
    out = []
    for d in repo.deploys:
        t = ts(d["deployed_at"])
        if t < t_onset - timedelta(hours=hours_before) or t > t_open + timedelta(hours=hours_after):
            continue
        if t <= t_onset:
            position, delta = "before_onset", round((t_onset - t).total_seconds() / 60)
        elif t <= t_open:
            position, delta = "between_onset_and_report", None
        else:
            position, delta = "after_report", None
        reasons = relevance(repo, issue, d)
        if position == "after_report" and not reasons:
            continue  # later and unrelated: noise
        hours_late = round((t - t_open).total_seconds() / 3600, 1)
        out.append({
            "ref": deploy_ref(d), "deployed_at": d["deployed_at"], "summary": d["summary"],
            "files_changed": d["files_changed"], "position": position, "delta_minutes": delta,
            "ruled_out": position == "after_report",
            "ruled_out_reason": (f"Deployed {d['deployed_at'][:10]}, {hours_late}h AFTER the issue was opened "
                                 f"({issue['opened_at'][:10]}); it cannot be the cause."
                                 + ("" if d["rollback_available"] else " Note: it has no rollback, so watch for new symptoms since.")
                                 ) if position == "after_report" else None,
            "relevance": reasons,
        })
    return {"issue": issue_id, "opened_at": issue["opened_at"], "onset": start, "onset_evidence": phrase,
            "deploys": out}


def match_stack_to_deploys(repo: Repo, issue_id: str) -> dict:
    frames = stack_frames(repo.issues[issue_id])
    files = {f.split(":")[0] for f in frames}
    hits = [{"ref": deploy_ref(d), "deployed_at": d["deployed_at"],
             "matching_files": sorted(files & {p.rsplit("/", 1)[-1] for p in d["files_changed"]})}
            for d in repo.deploys]
    return {"issue": issue_id, "frames": frames, "matches": [h for h in hits if h["matching_files"]]}


def relevance(repo: Repo, issue: dict, d: dict) -> list[str]:
    """Why a deploy might plausibly touch this issue. Empty list = no link found."""
    text = f"{issue['title']} {issue['body']}"
    reasons = []
    if m := match_stack_to_deploys(repo, issue["id"])["matches"]:
        if any(h["ref"] == deploy_ref(d) for h in m):
            reasons.append("changed files appear in the stack trace")
    if shared := entities(text) & entities(d["summary"]):
        reasons.append(f"names {', '.join(sorted(shared))}, as the issue does")
    service_words = d["service"].replace("-service", "").replace("-", " ")
    if re.search(rf"\b{re.escape(service_words)}\b", text, re.I) and service_words not in ("frontend",):
        reasons.append(f"issue mentions {service_words}")
    best = match_runbooks(repo, issue["id"])["ranked"][:1]
    if best and best[0]["score"] >= 3 and d["service"] in repo.runbooks[best[0]["path"]]:
        reasons.append(f"matched runbook {best[0]['path']} names {d['service']}")
    return reasons


# ---------------------------------------------------------------- runbooks

def _terms(text: str) -> set[str]:
    words = re.findall(r"/[\w/]+|\w[\w.-]*\w", text.lower())
    return {w for w in words if len(w) >= 3 and w not in _STOP and not w.isdigit()} | set(re.findall(r"\b5\d\d\b", text))


def match_runbooks(repo: Repo, issue_id: str) -> dict:
    """Rank runbooks by overlap between the issue and each runbook's title + Symptoms section."""
    issue = repo.issues[issue_id]
    issue_terms = _terms(f"{issue['title']} {issue['body']}") | {f.split(":")[0].lower() for f in stack_frames(issue)}
    ranked = []
    for path, text in repo.runbooks.items():
        secs = sections(text)
        title = text.splitlines()[0]
        symptoms = next((v for k, v in secs.items() if k.lower().startswith("symptom")), "")
        matched = sorted(issue_terms & (_terms(title + " " + symptoms) | _frames_in(text)))
        ranked.append({"path": path, "title": title.lstrip("# "), "score": len(matched), "matched_terms": matched,
                       "sections": [k for k in secs if k != "_preamble"]})
    ranked.sort(key=lambda r: -r["score"])
    return {"issue": issue_id, "ranked": ranked}


def _frames_in(text: str) -> set[str]:
    return {f.lower() for f in re.findall(r"\b\w+\.(?:java|py|go|ts)\b", text)}


def runbook_section(text: str, *names: str) -> str:
    """Body of the first section whose title starts with one of `names` (case-insensitive)."""
    for title, body in sections(text).items():
        if any(title.lower().startswith(n.lower()) for n in names):
            return body.strip()
    return ""


# ---------------------------------------------------------------- timeline

def timeline(repo: Repo) -> list[dict]:
    events = []
    for issue in repo.issues.values():
        events.append({"at": issue["opened_at"], "kind": "issue", "ref": issue["id"], "label": issue["title"]})
        start, phrase = onset(issue)
        if phrase:
            events.append({"at": start, "kind": "signal", "ref": issue["id"], "label": f"Symptoms start ({phrase})"})
    for d in repo.deploys:
        events.append({"at": d["deployed_at"], "kind": "deploy", "ref": deploy_ref(d), "label": d["summary"]})
    return sorted(events, key=lambda e: e["at"])


# ---------------------------------------------------------------- tool surface (LLM + heuristic + trace)

def handlers(repo: Repo) -> dict[str, Callable[..., object]]:
    """name -> callable, exactly as exposed to the model."""
    def read_file(path: str) -> str:
        if not path.startswith(("issues/", "deploys/", "runbooks/")) or ".." in path:
            raise ValueError("only issues/, deploys/ and runbooks/ are readable")
        return (repo.root / path).read_text()

    def list_issues() -> list[dict]:
        return [{"id": i["id"], "title": i["title"], "opened_at": i["opened_at"], "onset": onset(i)[0],
                 "deadline": deadline(i)} for i in repo.issues.values()]

    return {
        "list_issues": list_issues, "read_file": read_file,
        "deploys_near": lambda issue_id, hours_before=6: deploys_near(repo, issue_id, hours_before),
        "match_stack_to_deploys": lambda issue_id: match_stack_to_deploys(repo, issue_id),
        "match_runbooks": lambda issue_id: match_runbooks(repo, issue_id),
        "get_timeline": lambda: timeline(repo),
    }
