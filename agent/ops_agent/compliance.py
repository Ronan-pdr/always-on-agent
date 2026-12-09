"""Contract compliance: 7 policy rules per contract.

LLM path: one Claude Sonnet 5.5 call per contract (run in parallel), structured output, every
quote checked against the contract text. Heuristic path: explicit rules over the clause text.
A contract whose LLM review fails validation falls back to the heuristic, never to a guess.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel

from .grounding import is_grounded
from .loader import Repo, sections
from .schema import RULES, Finding
from .trace import CONTRACT_RULES_TOOL, Tracer, compliance_quote_step, findings_summary

SECTION_KEYS = {
    "data_residency": "data processing", "audit_rights": "audit", "termination": "term",
    "liability_cap": "liability", "subprocessors": "subprocessor",
    "breach_notification": "security incident", "governing_law": "governing law",
}
MATURE_LAW = ("england", "wales", "ireland", "delaware")
NEAR_EQUIVALENT_LAW = ("california",)  # strong privacy regime (CCPA/CPRA) but not on the named list
_NUM = {"one": 1, "two": 2, "three": 3, "six": 6, "twelve": 12}


def review_all(repo: Repo, client=None, model: str = "", tracer: Tracer | None = None) -> tuple[list[dict], list[str]]:
    """Returns (reviews, degraded contract paths). With no client, everything is heuristic."""
    tracer = tracer or Tracer("heuristic")
    if client is None:
        return [traced_heuristic_review(repo, p, tracer) for p in repo.contracts], []
    with ThreadPoolExecutor(max_workers=len(repo.contracts) or 1) as pool:
        futures = {p: pool.submit(llm_review, repo, p, client, model, tracer) for p in repo.contracts}
    reviews, degraded = [], []
    for path, fut in futures.items():
        try:
            reviews.append(fut.result())
        except Exception as exc:  # noqa: BLE001 - any failure degrades this one contract, not the run
            print(f"  compliance: {path} fell back to heuristic ({type(exc).__name__}: {exc})")
            reviews.append(traced_heuristic_review(repo, path, tracer))
            degraded.append(path)
    return reviews, degraded


def finalize(contract: str, vendor: str, findings: list[dict]) -> dict:
    statuses = {f["status"] for f in findings}
    status = "violations" if "violation" in statuses else "warnings" if "warning" in statuses else "compliant"
    return {"contract": contract, "vendor": vendor, "status": status, "findings": findings}


def vendor_name(text: str) -> str:
    m = re.search(r"\*\*Counterparty:\*\*\s*(.+)", text)
    return re.sub(r"\s*\(.*?\)\s*$", "", m[1]).strip() if m else "unknown"


# ---------------------------------------------------------------- LLM path

class _Review(BaseModel):
    findings: list[Finding]


SYSTEM = """You review vendor contracts against a compliance policy. For each of the 7 rules
({rules}) return exactly one finding:
- status: "ok" (meets the policy), "violation" (meets a stated violation condition), or "warning"
  (not a violation but short of the target, or needs legal judgment, e.g. a jurisdiction that may be "similar").
- clause: the section, e.g. "§2".
- quote: copied VERBATIM from the contract (you may join verbatim fragments with " ... "). It is machine-checked.
- reasoning: one sentence, cite the numbers (days, hours, months).
- remediation: the amendment to ask for, or null when status is "ok".
Silence on a rule counts as the policy says (e.g. silence on residency is a violation).

<policy>
{policy}
</policy>"""


def llm_review(repo: Repo, path: str, client, model: str, tracer: Tracer | None = None) -> dict:
    tracer = tracer or Tracer("live")
    text = repo.contracts[path]
    feedback = ""
    for _ in range(2):  # one repair round, then give up and let the caller fall back
        response = client.beta.messages.parse(
            model=model,
            max_tokens=8000,
            system=[{"type": "text", "text": SYSTEM.format(rules=", ".join(RULES), policy=repo.policy),
                     "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": f"<contract path=\"{path}\">\n{text}\n</contract>{feedback}"}],
            output_format=_Review,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("model refused")
        findings = [f.model_dump() for f in response.parsed_output.findings]
        problems = _check(findings, text)
        tracer.add("model_call", f"{model} reviews {path} against the 7 policy rules", contract=path,
                   output_summary=findings_summary(findings), status="rejected" if problems else "ok",
                   text="\n".join(problems) or None)
        if not problems:
            review = finalize(path, vendor_name(text), sorted(findings, key=lambda f: RULES.index(f["rule"])))
            compliance_quote_step(tracer, repo, review)
            return review
        feedback = "\n\nYour previous answer was rejected:\n- " + "\n- ".join(problems) + "\nFix these."
    raise ValueError("; ".join(problems))


def _check(findings: list[dict], text: str) -> list[str]:
    problems = []
    rules = [f["rule"] for f in findings]
    if sorted(rules) != sorted(RULES):
        problems.append(f"need exactly one finding per rule {list(RULES)}, got {rules}")
    for f in findings:
        if not is_grounded(f["quote"], text):
            problems.append(f"{f['rule']}: quote not found verbatim in contract: {f['quote']!r}")
    return problems


# ---------------------------------------------------------------- heuristic path

def traced_heuristic_review(repo: Repo, path: str, tracer: Tracer) -> dict:
    review = heuristic_review(repo, path)
    tracer.add("tool", f"Applies the 7 policy rules to {path}", tool=CONTRACT_RULES_TOOL, input={"contract": path},
               output_summary=findings_summary(review["findings"]), contract=path, status="ok")
    compliance_quote_step(tracer, repo, review)
    return review


def heuristic_review(repo: Repo, path: str) -> dict:
    text = repo.contracts[path]
    numbered = {k: v for k, v in sections(text).items() if re.match(r"\d+\.", k)}
    findings = []
    for rule in RULES:
        title, body = next(((k, v) for k, v in numbered.items() if SECTION_KEYS[rule] in k.lower()), ("", ""))
        clause = f"§{title.split('.')[0]}" if title else "n/a"
        status, quote, reasoning, fix = RULE_CHECKS[rule](body.strip())
        findings.append({"rule": rule, "status": status, "clause": clause, "quote": quote or "(no clause)",
                         "reasoning": reasoning, "remediation": None if status == "ok" else fix})
    return finalize(path, vendor_name(text), findings)


def _sentence(body: str, pattern: str) -> str | None:
    return next((s.strip() for s in re.split(r"(?<=\.)\s+", body) if re.search(pattern, s, re.I)), None)


def _num(token: str) -> int:
    return int(token) if token.isdigit() else _NUM.get(token.lower(), 0)


def _residency(body):
    fix = "EU customer data processed in the EU/EEA only."
    if q := _sentence(body, r"any region|United States|Singapore|Malaysia|relocate|does not guarantee"):
        return "violation", q, "Allows EU customer data to be processed outside the EU.", fix
    if q := _sentence(body, r"exclusively within the (EU|European|EEA)|EU/EEA only"):
        return "ok", q, "EU/EEA-only processing.", None
    return "violation", None, "Contract is silent on data residency.", fix


def _audit(body):
    fix = "Audit on 30 days' notice, at least annually."
    q = _sentence(body, r"(\d+) days'? (written )?notice")
    if not q:
        return "violation", None, "No audit right with a stated notice period.", fix
    days = int(re.search(r"(\d+) days", q)[1])
    if days > 90:
        return "violation", q, f"{days} days' notice exceeds the 90-day violation threshold.", fix
    if days > 30:
        return "warning", q, f"{days} days is within the 90-day limit but above the 30-day target.", fix
    return "ok", q, f"{days} days' notice meets the 30-day target.", None


def _termination(body):
    fix = "Termination for convenience on 90 days' notice or less."
    if q := _sentence(body, r"convenience is not permitted|no termination for convenience"):
        return "violation", q, "Termination for convenience is excluded.", fix
    if (q := _sentence(body, r"convenience")) and (m := re.search(r"(\d+) days", q)):
        days = int(m[1])
        return ("ok", q, f"{days} days <= 90.", None) if days <= 90 else \
               ("violation", q, f"{days} days > 90.", fix)
    return "violation", None, "No termination-for-convenience right.", fix


def _liability(body):
    fix = "Cap of at least 12 months' fees; data breach carved out of the cap."
    q = _sentence(body, r"capped at")
    m = q and re.search(r"(\d+|one|two|three|six|twelve)(?: \(\d+\))? months", q)
    months = _num(m[1]) if m else 0
    breach_capped = _sentence(body, r"(applies to all claims|including).*(breach)")
    if not q or months < 12:
        return "violation", q, f"Cap is {months or 'not'} months of fees, below the 12-month floor.", fix
    if breach_capped:
        return "violation", f"{q} ... {breach_capped}", "Data breach claims are inside the cap.", fix
    return "ok", q, f"{months} months meets the floor; breach liability is not capped.", None


def _subprocessors(body):
    fix = "30 days' prior written notice before any new subprocessor."
    if q := _sentence(body, r"without (prior )?notice"):
        return "violation", q, "No notice requirement at all.", fix
    if (q := _sentence(body, r"notice before")) and (m := re.search(r"(\d+) days", q)) and int(m[1]) >= 30:
        return "ok", q, f"{m[1]} days' prior notice meets the requirement.", None
    if q := _sentence(body, r"within \d+ days of any change|after"):
        return "violation", q, "Notice comes after the change, not before it.", fix
    return "violation", _sentence(body, r"subprocessor"), "No prior-notice requirement.", fix


def _breach(body):
    fix = "Notify within 72 hours of detection."
    q = _sentence(body, r"notify")
    m = q and re.search(r"within (\d+) hours", q)
    if not m:
        return "violation", q, "No specific notification window.", fix
    hours = int(m[1])
    if hours > 72:
        clock = " and the clock starts at confirmation, not detection" if "confirm" in q.lower() else ""
        return "violation", q, f"{hours}h > 72h{clock}.", fix
    return "ok", q, f"{hours}h <= 72h.", None


def _law(body):
    q = _sentence(body, r"governed by|laws of")
    low = (q or "").lower()
    if any(j in low for j in MATURE_LAW):
        return "ok", q, "Named in the policy as a mature data-protection jurisdiction.", None
    if any(j in low for j in NEAR_EQUIVALENT_LAW):
        return "warning", q, "Not on the named list but has a strong privacy regime; legal to confirm it is 'similar'.", \
            "Legal review; prefer England & Wales, Ireland or Delaware."
    return "violation", q, "Not a recognised mature data-protection regime under this policy.", \
        "England & Wales, Ireland or Delaware."


RULE_CHECKS = {
    "data_residency": _residency, "audit_rights": _audit, "termination": _termination,
    "liability_cap": _liability, "subprocessors": _subprocessors,
    "breach_notification": _breach, "governing_law": _law,
}
