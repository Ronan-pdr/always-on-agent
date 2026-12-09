#!/usr/bin/env python3
"""Compute contract term, renewal and notice deadlines from contracts/*.md.

Tools establish facts, the model makes judgments: the compliance routine runs this
instead of doing date arithmetic in its head. Anything the regexes cannot read is
listed under "unparsed" so the routine fills it in by hand (and says so).

Stdlib only.

  python3 scripts/contract_deadlines.py                 # markdown table
  python3 scripts/contract_deadlines.py --json          # JSON on stdout
  python3 scripts/contract_deadlines.py --out reports/deadlines.json
  python3 scripts/contract_deadlines.py --today 2026-12-09
"""
import argparse
import calendar
import datetime as dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ALERT_WINDOW_DAYS = 90

EFFECTIVE = re.compile(r"\*\*Effective:\*\*\s*(\d{4}-\d{2}-\d{2})")
VENDOR = re.compile(r"\*\*Counterparty:\*\*\s*([^(\n]+)")
INITIAL_TERM = [
    re.compile(r"initial (?:term of )?(\d+)[- ](year|month)s?", re.I),
    re.compile(r"runs for (\d+) (year|month)s?", re.I),
]
RENEWAL = re.compile(r"renews automatically for successive (\d+)[- ](year|month)", re.I)
NOTICE = re.compile(r"(?:not less than|at least) (\d+) days before the end", re.I)
CONVENIENCE_DAYS = re.compile(r"terminat\w* for convenience[^.]*?on (\d+) days", re.I)
CONVENIENCE_BANNED = re.compile(r"termination for convenience is not permitted", re.I)


def add_months(d, months):
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def to_months(n, unit):
    return int(n) * (12 if unit.lower() == "year" else 1)


def sentence(text, match):
    """The sentence around a regex match, used as a verbatim evidence quote."""
    start = max(text.rfind(".", 0, match.start()), text.rfind("\n", 0, match.start())) + 1
    end = text.find(".", match.end())
    return text[start:end + 1 if end != -1 else len(text)].strip()


def analyse(path, today):
    text = path.read_text()
    out = {"contract": path.stem, "vendor": None, "effective": None, "initial_term_months": None,
           "renewal_term_months": None, "non_renewal_notice_days": None,
           "termination_for_convenience": None, "current_term_end": None,
           "next_deadline": None, "alert": False, "evidence": {}, "unparsed": []}

    if m := VENDOR.search(text):
        out["vendor"] = m.group(1).strip().rstrip('"').strip()
    if m := EFFECTIVE.search(text):
        out["effective"] = m.group(1)
    else:
        out["unparsed"].append("effective")

    for rx in INITIAL_TERM:
        if m := rx.search(text):
            out["initial_term_months"] = to_months(*m.groups())
            out["evidence"]["term"] = sentence(text, m)
            break
    else:
        out["unparsed"].append("initial_term")

    if m := RENEWAL.search(text):
        out["renewal_term_months"] = to_months(*m.groups())
        out["evidence"]["renewal"] = sentence(text, m)
    if m := NOTICE.search(text):
        out["non_renewal_notice_days"] = int(m.group(1))
        out["evidence"]["notice"] = sentence(text, m)
    elif out["renewal_term_months"]:
        out["unparsed"].append("non_renewal_notice")

    if m := CONVENIENCE_BANNED.search(text):
        out["termination_for_convenience"] = {"allowed": False, "notice_days": None}
        out["evidence"]["convenience"] = sentence(text, m)
    elif m := CONVENIENCE_DAYS.search(text):
        out["termination_for_convenience"] = {"allowed": True, "notice_days": int(m.group(1))}
        out["evidence"]["convenience"] = sentence(text, m)
    else:
        out["unparsed"].append("termination_for_convenience")

    if not (out["effective"] and out["initial_term_months"]):
        return out

    # Roll the term forward to the one that contains today.
    end = add_months(dt.date.fromisoformat(out["effective"]), out["initial_term_months"])
    while out["renewal_term_months"] and end <= today:
        end = add_months(end, out["renewal_term_months"])
    out["current_term_end"] = end.isoformat()

    if out["renewal_term_months"] and out["non_renewal_notice_days"] is not None:
        date = end - dt.timedelta(days=out["non_renewal_notice_days"])
        kind = "non-renewal notice"
        action = (f"Send non-renewal notice by {date}, or the contract auto-renews for "
                  f"{out['renewal_term_months'] // 12 or out['renewal_term_months']} "
                  f"{'year(s)' if out['renewal_term_months'] >= 12 else 'month(s)'} until "
                  f"{add_months(end, out['renewal_term_months'])}.")
    elif not out["renewal_term_months"]:
        date, kind = end, "expiry"
        action = f"Contract expires on {date} with no renewal clause: renew, replace or wind down before then."
    else:
        return out

    days_left = (date - today).days
    if days_left < 0:
        kind += " (missed)"
        action = (f"Deadline {date} has passed: the contract runs to {end}"
                  + (f" and then renews to {add_months(end, out['renewal_term_months'])}." if out["renewal_term_months"] else "."))
    out["next_deadline"] = {"date": date.isoformat(), "kind": kind, "days_left": days_left, "action": action}
    out["alert"] = days_left <= ALERT_WINDOW_DAYS
    return out


def markdown(result):
    rows = ["| Contract | Effective | Current term ends | Next deadline | Days left | Termination for convenience |",
            "|---|---|---|---|---|---|"]
    for c in result["contracts"]:
        d = c["next_deadline"] or {}
        tfc = c["termination_for_convenience"]
        tfc_txt = "?" if tfc is None else (f"{tfc['notice_days']} days' notice" if tfc["allowed"] else "not permitted")
        flag = " 🚨" if c["alert"] else ""
        rows.append(f"| {c['vendor'] or c['contract']} | {c['effective']} | {c['current_term_end']} | "
                    f"{d.get('kind', '?')} {d.get('date', '?')} | {d.get('days_left', '?')}{flag} | {tfc_txt} |")
    unparsed = [f"{c['contract']}: {', '.join(c['unparsed'])}" for c in result["contracts"] if c["unparsed"]]
    if unparsed:
        rows.append("\nUnparsed (fill in by hand): " + "; ".join(unparsed))
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.datetime.now(dt.timezone.utc).date())
    ap.add_argument("--json", action="store_true", help="print JSON instead of a markdown table")
    ap.add_argument("--out", type=pathlib.Path, help="also write the JSON to this file")
    ap.add_argument("--contracts", type=pathlib.Path, default=ROOT / "contracts")
    args = ap.parse_args()

    result = {"as_of": args.today.isoformat(), "alert_window_days": ALERT_WINDOW_DAYS,
              "contracts": [analyse(p, args.today) for p in sorted(args.contracts.glob("*.md"))]}
    result["contracts"].sort(key=lambda c: (c["next_deadline"] or {}).get("days_left", 10**6))

    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(payload)
    print(payload if args.json else markdown(result), end="" if args.json else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
