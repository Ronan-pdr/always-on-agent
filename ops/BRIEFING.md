# On-call briefing · 2026-05-20 07:34 UTC

> P0 PROD-4521: NullPointerException in PaymentService at checkout (payment-service v4.8.2); same root cause now hits PROD-4487 (tenant-config-service v3.2.1). Before 07:58 UTC: roll back tenant-config-service to v3.2.0.

**Deadline:** 07:58 UTC, Acme's CTO is on a call with our CSM
**Open:** P0 1, P1 1, P2 2, not_incident 1 · **Root causes:** 3 · **Compliance:** 10 violations, 2 warnings
**Since last run:** first run (baseline)
<sub>run `run-2026-12-09T13-44-02Z` · mode `heuristic` · 0 tool calls · 0.0s</sub>

## Incidents

### P0 · PROD-4521 · NullPointerException in PaymentService at checkout
_confidence 0.90 · cluster `guest-checkout` · linked PROD-4487 · owner #payments-oncall_

**Likely cause.** payment-service@v4.8.2 ('Add guest checkout support') shipped 14 min before the failure and changed PaymentService.java, PaymentController.java, CheckoutRequest.java; the stack trace frames (PaymentService.java:142, PaymentController.java:67) are in those files. Same root cause as PROD-4487: one fix, wider blast radius.
- **mitigate**: Roll back payment-service to v4.8.1. (#payments-oncall, risk low) _(needs human)_
- **fix**: Hotfix per runbook: a null check at line 142, falling back to the request's paymentMethodToken. Add a regression test. (tom.bryce@bts-synthetic.example, risk low) _(needs human)_
- **communicate**: Merge with PROD-4487: one incident channel, one status entry. (incident commander, risk none)
- Ruled out: DB connection pool exhaustion (No TimeoutException; the stack trace is a deterministic NullPointerException in our code.); Upstream payment-provider outage (Failure is an exception inside our code, not an upstream error or timeout.)
- Evidence: "at com.bts.payments.PaymentService.processCharge(PaymentService.java:142)" (issues/PROD-4521.json)

### P1 · PROD-4487 · Customer 'cannot complete checkout' (Acme Corp, 2400 users)
_confidence 0.85 · cluster `guest-checkout` · linked PROD-4521 · owner CSM + #payments-oncall_

**Likely cause.** 13 min before symptoms began, tenant-config-service@v3.2.1 shipped: 'Enable feature flag 'guest-checkout' for cohort B (Acme Corp included)'. Same root cause as PROD-4521: one fix, wider blast radius.
- **mitigate**: Roll back tenant-config-service to v3.2.0, undoing "Enable feature flag 'guest-checkout' for cohort B (Acme Corp included)". (#payments-oncall, risk low) _(needs human)_
- **communicate**: Merge with PROD-4521: one incident channel, one status entry. (incident commander, risk none)
- **communicate**: Brief stakeholders before 07:58 UTC (Acme's CTO is on a call with our CSM): cause, mitigation, ETA. (CSM, risk none) _(needs human)_
- **do not**: roll back frontend@v12.4.1: it only changed src/pages/pricing.tsx.
- Ruled out: frontend@v12.4.1 (06:50) (Only changed src/pages/pricing.tsx; nothing ties it to this failure.); Upstream provider outage (Other tenants are fine; an upstream outage would not be tenant-specific.)
- Evidence: "Enterprise customer Acme Corp (2,400 seats) reporting that none of their users can complete checkout as of 07:25 UTC." (issues/PROD-4487.json)

### P2 · PROD-4498 · Login endpoint occasionally returns 502 for ~30s windows
_confidence 0.75 · cluster `auth-502-windows` · owner auth on-call_

**Likely cause.** No deploy precedes the symptoms. Matches runbook 'Runbook: Login 502 Windows': Connection pool exhaustion on the auth-service → users-db link. The auth service holds connections for the duration of the bcrypt hash check, which is intentionally slow. Under load spikes, the pool drains faster than it refills.
- **investigate**: Confirm: ssh to an auth-service pod and run curl localhost:9090/metrics | grep db_pool. If db_pool_idle is 0 during the 502 windows, that's the cause. (auth on-call, risk none) _(needs human)_
- **mitigate**: Short-term: bump DB_POOL_SIZE in auth-service/config/prod.yaml from 30 to 60 and redeploy. (auth on-call, risk low) _(needs human)_
- **fix**: Long-term: switch to argon2id (faster than bcrypt at the same security level) — tracked in PROD-4221. (auth on-call, risk medium) _(needs human)_
- **do not**: scale up auth-service pods. More pods = more pool drain on the same database.
- **do not**: increase load balancer timeout. That hides the symptom, doesn't fix the cause.
- Ruled out: auth-service@v6.0.0 (Deployed 2026-05-14, 34.0h AFTER the issue was opened (2026-05-12); it cannot be the cause. Note: it has no rollback, so watch for new symptoms since.)
- Evidence: "Synthetic monitoring detected 3 separate 502 windows in the last 24 hours on POST /auth/login." (issues/PROD-4498.json)

### P2 · PROD-4519 · Slow image uploads in mobile app
_confidence 0.55 · cluster `cdn-upload-latency` · owner signing-service on-call_

**Likely cause.** signing-service@v2.1.4 (Reduce URL TTL for security review) is the closest suspect and is named in runbooks/cdn-upload-latency.md, but symptoms began around 2026-05-16 09:42 ('2 days ago'), before the deploy at 2026-05-17 11:22. Partial match: verify before acting.
- **investigate**: Compare upload latency by region (CDN dashboard → "Uploads → POST" panel). If only one region is bad, file with the CDN vendor. If all regions are bad simultaneously, it's our problem. (signing-service on-call, risk none) _(needs human)_
- **mitigate**: Roll back signing-service to v2.1.3. (signing-service on-call, risk medium) _(needs human)_
- **communicate**: signing-service v2.1.4 was a security-driven change: get security sign-off before reverting it. (yuki.tanaka@bts-synthetic.example + security, risk none) _(needs human)_
- **do not**: revert signing-service v2.1.4 silently: it was a security-driven change.
- Ruled out: Client app regression (iOS and Android are both affected and server-side latency rose: not a single client build.)
- Evidence: "Started intermittently 2 days ago, now consistent." (issues/PROD-4519.json)

## Not incidents

- PROD-4506 · Add support for parallel batch jobs in worker pool: Relabel as 'enhancement', remove from the incident queue and route to backlog grooming.

## Contract compliance

| Contract | Status | Violations | Warnings |
|---|---|---|---|
| Acme Data Platform Ltd. | violations | data_residency, subprocessors, breach_notification | audit_rights, governing_law |
| Globex Messaging Inc. | compliant | - | - |
| Sirius Storage SDN BHD | violations | data_residency, audit_rights, termination, liability_cap, subprocessors, breach_notification, governing_law | - |

## Agent actions

- `proposed` issue_update → PROD-4521: severity=P0, link PROD-4487, triage comment
- `needs_human` remediation → PROD-4521: Roll back payment-service to v4.8.1.
- `proposed` issue_update → PROD-4487: severity=P1, link PROD-4521, triage comment
- `needs_human` remediation → PROD-4487: Roll back tenant-config-service to v3.2.0, undoing "Enable feature flag 'guest-checkout' for cohort B (Acme Corp included)".
- `proposed` issue_update → PROD-4498: severity=P2, triage comment
- `needs_human` remediation → PROD-4498: Short-term: bump DB_POOL_SIZE in auth-service/config/prod.yaml from 30 to 60 and redeploy.
- `proposed` issue_update → PROD-4519: severity=P2, triage comment
- `needs_human` remediation → PROD-4519: Roll back signing-service to v2.1.3.
- `proposed` issue_update → PROD-4506: relabel enhancement, no severity
- `proposed` github_issue → compliance: acme-data-platform (3 violations, 2 warnings): one issue per contract
- `proposed` github_issue → compliance: sirius-storage (7 violations): one issue per contract

_Guardrail: production changes (rollbacks, flag flips, config) are proposed only; a human executes them._
