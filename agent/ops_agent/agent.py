"""One run of the always-on ops agent: load -> triage + compliance (in parallel) -> report -> actions."""

from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import compliance, heuristic, llm, state
from . import report as R
from . import tools as T
from .actions import run_actions
from .loader import Repo, iso, ts
from .schema import Report
from .trace import Tracer, heuristic_triage_steps

TRIAGE_MODEL = "claude-opus-5-5"
EXTRACTION_MODEL = "claude-sonnet-5-5"
SOURCES = ["issues/*.json", "deploys/recent.json", "runbooks/*.md", "contracts/*.md", "compliance-policy.md"]


def make_client():
    """An Anthropic client when credentials are configured, else None (-> heuristic mode)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic
    return anthropic.Anthropic(max_retries=3)


def data_clock(repo: Repo) -> str:
    """The synthetic data is frozen in time, so 'now' is the latest event, rounded up to the minute."""
    latest = max([ts(i["opened_at"]) for i in repo.issues.values()] + [ts(d["deployed_at"]) for d in repo.deploys])
    return iso(latest.replace(second=0) + timedelta(minutes=1))


def run(root: Path, *, use_llm: bool = True, act: bool = False, gh: bool = False, as_of: str | None = None) -> dict:
    started = time.monotonic()
    repo = Repo.load(root)
    as_of = as_of or data_clock(repo)
    now = datetime.now(UTC)
    client = make_client() if use_llm else None
    degraded: list[str] = []
    tool_calls = 0
    tracer = Tracer("live" if client else "heuristic")

    with ThreadPoolExecutor(max_workers=1) as pool:
        contracts = pool.submit(compliance.review_all, repo, client, EXTRACTION_MODEL, tracer)
        incidents = None
        if client:
            try:
                print(f"triage: {TRIAGE_MODEL} tool loop")
                incidents, headline, tool_calls = llm.run_triage(repo, client, TRIAGE_MODEL, as_of, tracer)
            except Exception as exc:  # noqa: BLE001 - any API or validation failure -> heuristic fallback
                print(f"triage: LLM failed ({type(exc).__name__}: {exc}); falling back to heuristic")
                degraded.append("triage")
        if incidents is None:
            incidents, headline = heuristic.triage(repo)
            tracer.source = "heuristic"
            heuristic_triage_steps(tracer, repo, incidents, headline)
        reviews, degraded_contracts = contracts.result()
    degraded += [f"compliance:{p}" for p in degraded_contracts]
    llm_ran = client is not None and "triage" not in degraded

    incidents = R.sort_incidents(incidents)
    reviews = sorted(reviews, key=lambda c: c["contract"])
    changes, new_state = state.diff(repo, root / "ops/state.json")
    run_id = f"run-{now:%Y-%m-%dT%H-%M-%SZ}"
    report = {
        "schema_version": "1.0",
        "run": {
            "id": run_id, "as_of": as_of, "generated_at": iso(now),
            "mode": "llm" if llm_ran else "heuristic",
            "models": ({"triage": TRIAGE_MODEL, "extraction": EXTRACTION_MODEL} if llm_ran
                       else {"triage": "heuristic", "extraction": "heuristic"}),
            "duration_s": 0.0, "tool_calls": tool_calls, "sources_read": SOURCES,
            "changes": changes, "degraded": degraded,
            "schedule": "every 15 min", "next_run_at": iso(now + timedelta(minutes=15)),
        },
        "summary": R.summary(repo, incidents, reviews, headline),
        "incidents": incidents,
        "timeline": T.timeline(repo),
        "compliance": reviews,
        "actions_log": [],
        "trace": tracer.to_dict(),
    }
    report["actions_log"] = run_actions(report, root, iso(now), act=act, gh=gh)
    report["run"]["duration_s"] = round(time.monotonic() - started, 1)
    Report.model_validate(report)  # the contract holds, or the run fails loudly
    state.save(root / "ops/state.json", new_state, run_id, {i["id"]: i["severity"] for i in incidents})
    return report
