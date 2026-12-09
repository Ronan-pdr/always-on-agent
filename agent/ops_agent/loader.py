"""Read the repo's operational data into plain Python objects. No interpretation here."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Repo:
    root: Path
    issues: dict[str, dict] = field(default_factory=dict)      # id -> issue
    deploys: list[dict] = field(default_factory=list)
    runbooks: dict[str, str] = field(default_factory=dict)     # path -> markdown
    contracts: dict[str, str] = field(default_factory=dict)    # path -> markdown
    policy: str = ""

    @classmethod
    def load(cls, root: Path) -> Repo:
        repo = cls(root=root)
        for path in sorted(root.glob("issues/*.json")):
            issue = json.loads(path.read_text())
            repo.issues[issue["id"]] = issue
        repo.deploys = sorted(json.loads((root / "deploys/recent.json").read_text())["deploys"],
                              key=lambda d: d["deployed_at"])
        repo.runbooks = {_rel(root, p): p.read_text() for p in sorted(root.glob("runbooks/*.md"))}
        repo.contracts = {_rel(root, p): p.read_text() for p in sorted(root.glob("contracts/*.md"))}
        repo.policy = (root / "compliance-policy.md").read_text()
        return repo

    def deploy(self, ref: str) -> dict | None:
        """Look up 'service@version'."""
        return next((d for d in self.deploys if deploy_ref(d) == ref), None)

    def source_text(self, source: str) -> str | None:
        """The text a quote with this `source` must appear in (anchors narrow JSON files)."""
        path, _, anchor = source.partition("#")
        if path.startswith("issues/"):
            issue = self.issues.get(Path(path).stem)
            return _flatten(issue) if issue else None
        if path == "deploys/recent.json":
            items = [self.deploy(anchor)] if anchor else self.deploys
            return "\n".join(_flatten(d) for d in items if d) or None
        return self.runbooks.get(path) or self.contracts.get(path) or (
            self.policy if path == "compliance-policy.md" else None)

    def fingerprint_inputs(self) -> dict[str, object]:
        """Stable, human-meaningful refs -> the content that defines them.
        Agent-written annotations (severity, labels, comments) are excluded so --act is not a 'change'."""
        out: dict[str, object] = {}
        for iid, issue in self.issues.items():
            out[f"issues/{iid}.json"] = {k: issue.get(k) for k in ("title", "body", "status", "opened_at")}
        for d in self.deploys:
            out[f"deploys/recent.json#{deploy_ref(d)}"] = d
        out.update(self.contracts)
        out["compliance-policy.md"] = self.policy
        return out


def deploy_ref(d: dict) -> str:
    return f"{d['service']}@{d['version']}"


def sections(markdown: str) -> dict[str, str]:
    """'## 2. Data Processing' -> {'2. Data Processing': body}; bold '**Title:**' blocks count too."""
    out, current = {}, "_preamble"
    for line in markdown.splitlines():
        m = re.match(r"^#{2,3}\s+(.*)$", line) or re.match(r"^\*\*(.+?):?\*\*:?\s*$", line)
        if m:
            current = m.group(1).strip().rstrip(":")
            out[current] = ""
        else:
            out[current] = out.get(current, "") + line + "\n"
    return out


def _rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def _flatten(obj) -> str:
    if isinstance(obj, dict):
        return "\n".join(f"{k}: {_flatten(v)}" for k, v in obj.items())
    if isinstance(obj, list):
        return ", ".join(_flatten(v) for v in obj)
    return str(obj)
