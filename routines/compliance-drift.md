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
3. Write `reports/<today>-compliance-drift.md`: a contract × rule matrix, then the details and a risk ranking of vendors.
4. For each **Violation** and **Needs legal review**, open a GitHub issue on this repo:
   - Title: `[Compliance] <Vendor> — <Policy section>: <short problem>`
   - Labels: `compliance`, `ops-agent`, `contract:<file-name-without-.md>` (+ `needs-legal-review` when applicable). Create a missing label first.
   - Body: the contract clause (quoted), the policy rule (quoted), why it fails, the remediation to negotiate, link to the report.
   - **Do not duplicate:** search open issues for the exact title first (`gh issue list --search "<title> in:title"`); skip if found.
   - If a previously opened issue is now compliant (contract changed), comment on it and close it.
5. Commit the report on branch `routine/<today>-compliance-drift` with message `ops-agent: compliance drift <today>`, push, and open a PR to `main` (main is protected).
