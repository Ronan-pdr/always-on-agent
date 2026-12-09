# Compliance drift — 2026-12-09

Run by `ops-agent` (routine `routines/compliance-drift.md`, v2). 3 contracts × 7 policy rules, plus contract deadlines.

> **TL;DR:** Sirius fails 6 of 7 rules and promises to report breaches "in due course". Globex, our only clean vendor, leaves in **37 days**: the most urgent item in this report is a renewal, not a violation.

Legend: ✅ compliant · ❌ violation · ⚠️ watch (passes the policy's violation test but is weaker than the requirement) · ⚖️ needs legal review

## Matrix

| Rule | Acme Data Platform | Globex Messaging | Sirius Storage |
|---|---|---|---|
| Data residency (EU stays in EU) | ❌ | ✅ | ❌ |
| Audit rights (≥30 days, violation if >90) | ⚠️ 60 days | ✅ | ❌ |
| Termination for convenience (≤90 days) | ✅ | ✅ | ❌ |
| Liability cap (≥12 months, incl. breach) | ✅ | ✅ | ❌ |
| Subprocessors (≥30 days prior notice) | ❌ | ✅ | ❌ |
| Breach notification (≤72 h) | ❌ | ✅ | ❌ |
| Governing law | ⚖️ | ✅ | ⚖️ |
| **Violations** | **3 (+1 legal review, 1 watch)** | **0** | **6 (+1 legal review)** |

## Deadlines
Computed by `scripts/contract_deadlines.py` (machine-readable copy: [`deadlines.json`](deadlines.json)). Alert window: 90 days.

| Contract | Effective | Current term ends | Next deadline | Days left | Termination for convenience |
|---|---|---|---|---|---|
| Globex Messaging Inc. | 2026-01-15 | 2027-01-15 | **expiry 2027-01-15** (no renewal clause) | **37** 🚨 | 60 days' notice |
| Acme Data Platform Ltd. | 2025-09-01 | 2028-09-01 | non-renewal notice by 2028-05-04 (else +1 year) | 512 | 90 days' notice |
| Sirius Storage SDN BHD | 2025-11-12 | 2030-11-12 | non-renewal notice by 2029-11-12 (else +5 years) | 1069 | not permitted |

- **Globex:** §4 "This Agreement runs for 12 months." No renewal clause, so the service stops on 2027-01-15 unless a new agreement is signed. Transactional SMS and email depend on it: decide renew or replace this month.
- **Sirius:** missing 2029-11-12 locks us in until **2035-11-12**, still with no termination for convenience.

## Risk ranking
0. **Globex Messaging**: urgent, but not a compliance problem. The reference contract expires on 2027-01-15. Start the renewal now, on the same terms.
1. **Sirius Storage**: critical. Fails 6 of 7 rules, and the 5-year term with no termination for convenience means we cannot get out. Escalate to procurement and legal.
2. **Acme Data Platform**: high. EU data may leave the EU, breach notice is 96 h, and there is no prior notice of new subprocessors. Renegotiate at the next renewal window (non-renewal notice is due 120 days before term end).
3. **Globex Messaging**: compliant. Use it as the reference contract, while it lasts (see 0).

## Acme Data Platform Ltd.
| Rule | Verdict | Contract says | Why |
|---|---|---|---|
| Data residency | ❌ | §2 "may process customer data in any region … including the United States, Ireland, and Singapore … does not guarantee residency" | Policy: any clause allowing US/APAC processing of EU data is a violation. |
| Audit rights | ⚠️ | §3 "once per calendar year, on not less than 60 days' written notice" | Not a violation (policy violation threshold is >90 days), but weaker than the 30-day requirement. Ask for 30 days at renewal. |
| Termination | ✅ | §4 "Termination for convenience … on 90 days' written notice" | ≤ 90 days. (The 120-day *non-renewal* notice is a different mechanism: calendar it.) |
| Liability cap | ✅ | §5 cap = 12 months' fees; uncapped for breach by gross negligence | Meets 12 months and does not exclude breach. |
| Subprocessors | ❌ | §6 "will update the list within 30 days of any change" | This notice comes *after* the change, not before. Policy requires ≥30 days *prior* written notice. |
| Breach notification | ❌ | §7 "within 96 hours of confirming a security incident" | 96 h > 72 h, and the clock starts at *confirming*, not *detecting*. |
| Governing law | ⚖️ | §8 California, United States | The policy names "US Delaware, or similar". California has a mature regime (CCPA/CPRA) but is not the named state, and "or similar" is not defined. v1 marked it compliant; v2 applies CLAUDE.md "ambiguity goes to a human". Likely outcome: accepted. |

## Globex Messaging Inc.
All 7 rules are compliant: EEA-only processing (§2), 30-day audit notice (§3), 60-day termination for convenience (§4), 12-month cap with breach carve-out (§5), 30-day prior subprocessor notice with right to object (§6), 24 h breach notice (§7), England & Wales (§8).

## Sirius Storage SDN BHD
| Rule | Verdict | Contract says | Why |
|---|---|---|---|
| Data residency | ❌ | §2 "stored in … Malaysia and Singapore … may relocate data … at its sole discretion" | EU data processed in APAC with no residency commitment. |
| Audit rights | ❌ | §3 "not less than 180 days' notice … once every two years … costs borne by the customer" | 180 days > 90-day violation threshold. |
| Termination | ❌ | §4 "Termination for convenience is not permitted during the initial term" (5 years; auto-renews 5 years; 365-day non-renewal notice) | Policy: excluding termination for convenience is a violation. |
| Liability cap | ❌ | §5 "capped at three (3) months of fees … including … data breach" | 3 months < 12 months. |
| Subprocessors | ❌ | §6 "may engage any subprocessor … without prior notice or consent" | No notice requirement. |
| Breach notification | ❌ | §7 "in due course" | No specific window stated. |
| Governing law | ⚖️ | §8 Malaysia | Malaysia has a data-protection law (PDPA 2010) but no EU adequacy decision. The policy says to avoid weak-enforcement jurisdictions without defining them, so legal must decide. |

## GitHub issues
- Already open: #1–#10 (one per ❌ and the Sirius ⚖️).
- **To open on the next routine run** (this v2 run was made on a branch, so it opened none):
  - `[Deadline] Globex Messaging — expiry on 2027-01-15` (labels `deadline`, `contract:globex-messaging`)
  - `[Compliance] Acme Data Platform — Governing law: California is not a named jurisdiction` (`needs-legal-review`)
  - `[Compliance] Acme Data Platform — Audit rights: 60 days' notice (policy asks 30)` (`watch`)
- Dedupe: #1–#10 predate the `ops-agent:key` marker and are matched by exact title.

## Open questions
1. **California (Acme) and Malaysia (Sirius)** need a legal reading of "or similar" and "weak enforcement". One answer settles both and should go into `compliance-policy.md` as a list.
2. **Globex expiry**: is there an order form or renewal outside the contract file? The repo has only the MSA. Check with procurement before raising alarm with the vendor.
3. **Acme liability**: the cap is lifted only for breaches caused by *gross negligence*. An ordinary-negligence breach is capped at 12 months. That meets the policy as written, but legal may want it flagged.

Score: `python3 scripts/eval.py`: 57/57 correctness checks, 0 rigor warnings (`--strict` passes).
