# Compliance drift — 2026-12-09

Run by `ops-agent` (routine `routines/compliance-drift.md`). 3 contracts × 7 policy rules.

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
| Governing law | ✅ | ✅ | ⚖️ |
| **Violations** | **3** | **0** | **6 (+1 legal review)** |

## Risk ranking
1. **Sirius Storage**: critical. Fails 6 of 7 rules, and the 5-year term with no termination for convenience means we cannot get out. Escalate to procurement and legal.
2. **Acme Data Platform**: high. EU data may leave the EU, breach notice is 96 h, and there is no prior notice of new subprocessors. Renegotiate at the next renewal window (non-renewal notice is due 120 days before term end).
3. **Globex Messaging**: compliant. Use it as the reference contract.

## Acme Data Platform Ltd.
| Rule | Verdict | Contract says | Why |
|---|---|---|---|
| Data residency | ❌ | §2 "may process customer data in any region … including the United States, Ireland, and Singapore … does not guarantee residency" | Policy: any clause allowing US/APAC processing of EU data is a violation. |
| Audit rights | ⚠️ | §3 "once per calendar year, on not less than 60 days' written notice" | Not a violation (policy violation threshold is >90 days), but weaker than the 30-day requirement. Ask for 30 days at renewal. |
| Termination | ✅ | §4 "Termination for convenience … on 90 days' written notice" | ≤ 90 days. (The 120-day *non-renewal* notice is a different mechanism: calendar it.) |
| Liability cap | ✅ | §5 cap = 12 months' fees; uncapped for breach by gross negligence | Meets 12 months and does not exclude breach. |
| Subprocessors | ❌ | §6 "will update the list within 30 days of any change" | This notice comes *after* the change, not before. Policy requires ≥30 days *prior* written notice. |
| Breach notification | ❌ | §7 "within 96 hours of confirming a security incident" | 96 h > 72 h, and the clock starts at *confirming*, not *detecting*. |
| Governing law | ✅ | §8 California, United States | Mature data-protection regime (CCPA/CPRA); the policy lists US jurisdictions as acceptable. |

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

## GitHub issues opened
One issue per ❌ and ⚖️ (10 total), labelled `compliance` + `contract:<vendor>`. The ⚠️ items are tracked in this report only.
