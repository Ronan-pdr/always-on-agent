# Routine: Compliance drift

Read `CLAUDE.md` first and follow its rules.

## Goal

Every contract in `contracts/` is checked against every rule in `compliance-policy.md`.
Each violation becomes one GitHub issue; the full picture goes into a report.

## Steps

1. Load `compliance-policy.md` and every `contracts/*.md`.
2. For each contract × each policy section (Data residency, Audit rights, Termination, Liability cap,
   Subprocessors, Data breach notification, Governing law), decide:
   - **Compliant** — quote the clause that satisfies the rule.
   - **Violation** — quote the clause and the policy line it breaks.
   - **Watch** — not a violation under the policy's explicit violation criteria, but weaker than the stated requirement.
   - **Needs legal review** — the policy wording does not clearly decide it.
   Silence on a topic counts as a violation where the policy says so.
   When the policy gives examples followed by "or similar" (governing law), only the jurisdictions it names are **Compliant**; any other one is **Needs legal review**.
3. **Deadlines.** Run `python3 scripts/contract_deadlines.py --out reports/deadlines.json` (the dashboard reads that file). Fill in by hand, and say so, anything it lists as `unparsed`.
4. Write `reports/<today>-compliance-drift.md`: a one-line TL;DR (dry wit allowed here only), the contract × rule matrix (it must stay the first table: `scripts/eval.py` parses it), a **Deadlines** table, the details, a risk ranking of vendors, **Open questions**, and the score line from `python3 scripts/eval.py`.
5. Open a GitHub issue on this repo for each **Violation**, **Needs legal review**, **Watch** and deadline with `alert: true`:
   - Title: `[Compliance] <Vendor> — <Policy section>: <short problem>`, or `[Deadline] <Vendor> — <kind> on <date>`.
   - Labels: `compliance`, `ops-agent`, `contract:<file-name-without-.md>` (+ `needs-legal-review`, `watch` or `deadline` when applicable). Create a missing label first.
   - Body: the contract clause (quoted), the policy rule (quoted), why it fails, the remediation to negotiate, link to the report. Last line: `<!-- ops-agent:key=<contract>/<rule-or-deadline> -->`, e.g. `acme-data-platform/audit-rights`.
   - **Do not duplicate:** list open issues once (`gh issue list --label ops-agent --state open --limit 200 --json number,title,body`) and skip a finding whose key marker **or** exact title is already there. The title wording can drift between runs; the key cannot.
   - If a previously opened issue is now compliant (contract changed), comment on it and close it.
6. Commit the report on branch `routine/<today>-compliance-drift` with message `ops-agent: compliance drift <today>`, push, and open a PR to `main` (main is protected).
