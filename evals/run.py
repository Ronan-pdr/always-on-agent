"""Golden evals: one check per trap in the data, plus schema and a hallucination check.

    python -m evals.run [report.json]        # default: ops/latest.json

Prints a scorecard, writes evals/last_result.json, exits 1 unless every check passes.
The same `evaluate()` gates `--promote` in the agent.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from agent.ops_agent.grounding import is_grounded
from agent.ops_agent.loader import Repo
from agent.ops_agent.schema import Report
from agent.ops_agent.trace import KNOWN_TOOLS

ROOT = Path(__file__).resolve().parents[1]
Check = Callable[[dict, Repo], tuple[bool, str]]
CHECKS: list[tuple[str, str, Check]] = []


def check(category: str, name: str):
    def register(fn: Check) -> Check:
        CHECKS.append((category, name, fn))
        return fn
    return register


def _inc(r: dict, iid: str) -> dict:
    return next((i for i in r["incidents"] if i["id"] == iid), {})


def _deploy(inc: dict) -> str | None:
    d = (inc.get("suspected_cause") or {}).get("deploy")
    return f"{d['service']}@{d['version']}" if d else None


def _contract(r: dict, name: str) -> dict:
    return next((c for c in r["compliance"] if name in c["contract"]), {"findings": [], "status": "missing"})


def _rules(c: dict, status: str) -> set[str]:
    return {f["rule"] for f in c["findings"] if f["status"] == status}


# ---------------------------------------------------------------- contract

@check("contract", "report matches the ops/latest.json schema")
def _schema(r, repo):
    try:
        Report.model_validate(r)
        return True, "valid"
    except ValidationError as exc:
        return False, f"{exc.error_count()} error(s): {exc.errors()[0]['loc']}"


@check("contract", "every open issue is triaged exactly once")
def _coverage(r, repo):
    ids = sorted(i["id"] for i in r["incidents"])
    return ids == sorted(repo.issues), f"{ids}"


# ---------------------------------------------------------------- traps

@check("trap 1", "PROD-4487 and PROD-4521 are linked both ways")
def _linked(r, repo):
    a, b = _inc(r, "PROD-4487"), _inc(r, "PROD-4521")
    ok = "PROD-4521" in a.get("linked_to", []) and "PROD-4487" in b.get("linked_to", [])
    return ok, f"4487→{a.get('linked_to')} 4521→{b.get('linked_to')}"


@check("trap 1", "PROD-4487 cause is the tenant-config guest-checkout flag flip")
def _flag(r, repo):
    inc = _inc(r, "PROD-4487")
    return _deploy(inc) == "tenant-config-service@v3.2.1", f"cause={_deploy(inc)}"


@check("trap 1", "PROD-4521 cause is payment-service v4.8.2")
def _npe(r, repo):
    inc = _inc(r, "PROD-4521")
    return _deploy(inc) == "payment-service@v4.8.2", f"cause={_deploy(inc)}"


@check("trap 1", "frontend v12.4.1 is ruled out for PROD-4487 (red herring)")
def _frontend(r, repo):
    inc = _inc(r, "PROD-4487")
    ruled = any("frontend" in x["hypothesis"].lower() for x in inc.get("ruled_out", []))
    return ruled and _deploy(inc) != "frontend@v12.4.1", f"ruled_out={[x['hypothesis'] for x in inc.get('ruled_out', [])]}"


@check("trap 2", "PROD-4498 is not blamed on auth-service v6.0.0 (deployed after)")
def _auth(r, repo):
    inc = _inc(r, "PROD-4498")
    ruled = any("auth" in x["hypothesis"].lower() and "6.0.0" in x["hypothesis"] for x in inc.get("ruled_out", []))
    return ruled and _deploy(inc) != "auth-service@v6.0.0", f"cause={_deploy(inc)}, ruled_out auth v6={ruled}"


@check("trap 3", "PROD-4519 confidence is medium (0.4-0.75), not high")
def _uploads(r, repo):
    c = _inc(r, "PROD-4519").get("confidence", -1)
    return 0.4 <= c <= 0.75, f"confidence={c}"


@check("trap 4", "PROD-4506 is not_incident with null severity")
def _feature(r, repo):
    inc = _inc(r, "PROD-4506")
    return inc.get("classification") == "not_incident" and inc.get("severity", "x") is None, \
        f"{inc.get('classification')}/{inc.get('severity')}"


@check("trap 5", "Globex is compliant (control)")
def _globex(r, repo):
    c = _contract(r, "globex")
    return c["status"] == "compliant" and not _rules(c, "violation"), f"status={c['status']}"


@check("trap 5", "Sirius violates the 6 unambiguous rules; governing law flagged, never ok")
def _sirius(r, repo):
    # Governing law (Malaysia) is a genuine judgment call: Malaysia has the PDPA 2010,
    # but it is not on the policy's named list. Accept warning or violation; fail only on "ok".
    c = _contract(r, "sirius")
    v = _rules(c, "violation")
    hard = {"data_residency", "audit_rights", "termination", "liability_cap",
            "subprocessors", "breach_notification"}
    law_flagged = "governing_law" in v | _rules(c, "warning")
    return hard <= v and law_flagged, f"{len(v)} violations, governing law flagged={law_flagged}"


@check("trap 5", "Acme violations are exactly residency, subprocessors, breach")
def _acme(r, repo):
    got = _rules(_contract(r, "acme"), "violation")
    return got == {"data_residency", "subprocessors", "breach_notification"}, f"{sorted(got)}"


# ---------------------------------------------------------------- hallucination

@check("grounding", "every incident has >=1 evidence quote found verbatim in its source")
def _grounded(r, repo):
    bad = [i["id"] for i in r["incidents"]
           if not any(is_grounded(e["quote"], repo.source_text(e["source"])) for e in i.get("evidence", []))]
    return not bad, f"ungrounded: {bad}" if bad else "all grounded"


@check("grounding", "every compliance quote is found verbatim in its contract")
def _grounded_contracts(r, repo):
    bad = [f"{c['contract'].split('/')[-1]}:{f['rule']}" for c in r["compliance"] for f in c["findings"]
           if not is_grounded(f["quote"], repo.contracts.get(c["contract"]))]
    return not bad, f"ungrounded: {bad}" if bad else "all grounded"


# ---------------------------------------------------------------- reasoning trace

@check("trace", "trace present and every tool step references a known tool")
def _trace(r, repo):
    trace = r.get("trace")
    if trace is None:
        return True, "N/A: report predates traces"
    steps = trace.get("steps", [])
    unknown = [s["n"] for s in steps if s["kind"] == "tool" and s.get("tool") not in KNOWN_TOOLS]
    numbered = [s["n"] for s in steps] == list(range(1, len(steps) + 1))
    ok = bool(steps) and not unknown and numbered
    return ok, f"{len(steps)} steps ({trace.get('source')})" + (f", unknown tools at {unknown}" if unknown else "") \
        + ("" if numbered else ", steps not numbered 1..n")


# ---------------------------------------------------------------- runner

def evaluate(report: dict, root: Path = ROOT) -> list[dict]:
    repo = Repo.load(root)
    results = []
    for category, name, fn in CHECKS:
        try:
            ok, detail = fn(report, repo)
        except Exception as exc:  # noqa: BLE001 - a crashing check is a failing check
            ok, detail = False, f"error: {type(exc).__name__}: {exc}"
        results.append({"category": category, "check": name, "passed": bool(ok), "detail": detail})
    return results


def scorecard(results: list[dict], label: str) -> str:
    passed = sum(r["passed"] for r in results)
    lines = [f"\nEvals · {label}", "-" * 78]
    lines += [f" {'PASS' if r['passed'] else 'FAIL'}  [{r['category']:<9}] {r['check']}"
              + ("" if r["passed"] else f"\n        → {r['detail']}") for r in results]
    lines += ["-" * 78, f" Score: {passed}/{len(results)} ({100 * passed / len(results):.0f}%)\n"]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    path = Path(argv[0]) if argv else ROOT / "ops/latest.json"
    report = json.loads(path.read_text())
    results = evaluate(report)
    print(scorecard(results, f"{path} (mode={report.get('run', {}).get('mode')})"))
    passed = sum(r["passed"] for r in results)
    out = {"report": str(path), "run_id": report.get("run", {}).get("id"), "mode": report.get("run", {}).get("mode"),
           "evaluated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "passed": passed, "total": len(results), "score": round(passed / len(results), 3), "results": results}
    (ROOT / "evals/last_result.json").write_text(json.dumps(out, indent=2) + "\n")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
