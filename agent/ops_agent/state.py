"""Always-on memory: fingerprints of every input, so each run reports what moved since the last one."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .loader import Repo


def fingerprints(repo: Repo) -> dict[str, str]:
    return {ref: hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]
            for ref, obj in repo.fingerprint_inputs().items()}


def diff(repo: Repo, state_path: Path) -> tuple[dict, dict]:
    """Returns (changes, new_state). Nothing is written here."""
    prev = json.loads(state_path.read_text()) if state_path.exists() else {}
    old, new = prev.get("fingerprints", {}), fingerprints(repo)
    changes = {
        "since_run": prev.get("run_id"),
        "new": sorted(set(new) - set(old)),
        "changed": sorted(k for k in set(new) & set(old) if new[k] != old[k]),
        "removed": sorted(set(old) - set(new)),
    }
    return changes, {"fingerprints": new}


def save(state_path: Path, state: dict, run_id: str, severities: dict[str, str | None]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"run_id": run_id, "severities": severities, **state}, indent=2) + "\n")
