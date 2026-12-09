# On-call briefing · 2026-05-20 07:34 UTC

> Acme checkout outage (PROD-4487, P1, CTO call at 07:58Z) is the known guest-checkout NPE at PaymentService.java:142 from payment-service v4.8.2 (PROD-4521). Enabling the cohort-B 'guest-checkout' flag in tenant-config-service v3.2.1 at 07:12Z exposed Acme to it, so on-call should revert that flag to v3.2.0 now, then hotfix line 142.

**Deadline:** 07:58 UTC, Acme's CTO is on a call with our CSM
**Open:** P1 2, P2 2, not_incident 1 · **Root causes:** 3 · **Compliance:** 9 violations, 4 warnings
**Since last run:** no changes
<sub>run `run-2026-12-09T13-47-37Z` · mode `llm` · 23 tool calls · 89.1s</sub>

## Incidents

### P1 · PROD-4521 · NullPointerException in PaymentService at checkout
_confidence 0.90 · cluster `guest-checkout-npe` · linked PROD-4487 · owner tom.bryce@bts-synthetic.example (v4.8.2 author) / #payments-oncall_

**Likely cause.** payment-service v4.8.2 ('Add guest checkout support') changed PaymentService.java and PaymentController.java. Both appear in the stack trace, and symptoms started 14 minutes after the deploy. The runbook names this exact bug: customer.savedPaymentMethod is null for guest-checkout customers at PaymentService.java:142. This is also the root cause of PROD-4487, where the cohort-B flag rollout exposed more users to the bug.
- **fix**: Hotfix PaymentService.java:142: add a null check on customer.savedPaymentMethod that falls back to the request's paymentMethodToken. Deploy as v4.8.3. (tom.bryce@bts-synthetic.example, risk medium) _(needs human)_
- **mitigate**: If the hotfix can't ship quickly and errors continue outside cohort B, roll back payment-service to v4.8.1 (rollback available). This removes guest checkout for every tenant, so turn off the 'guest-checkout' flags at the same time. (#payments-oncall, risk medium) _(needs human)_
- **investigate**: This issue has been open about 17h. Check the current /checkout p99 and error rate to see if it is still active, and which tenants and flags the failing requests belong to. (#payments-oncall, risk none)
- **do not**: bump db.pool.max to 50. The stack trace is an NPE in our code, not connection pool exhaustion.
- **do not**: widen the 'guest-checkout' flag rollout until the line-142 fix is deployed.
- Ruled out: Database connection pool exhaustion (runbook check 3) (Sampled stack traces show a NullPointerException at PaymentService.java:142, not pool or timeout errors.); Stripe upstream degradation (The failure is an NPE inside our own PaymentService.processCharge, in a file changed by v4.8.2 14 minutes before onset. It is not a timeout from Stripe.)
- Evidence: "p99 latency on /checkout has jumped from 800ms to 8.2s over the last 14 minutes. Error rate is up 340%." (issues/PROD-4521.json)

### P1 · PROD-4487 · Customer 'cannot complete checkout' (Acme Corp, 2400 users)
_confidence 0.85 · cluster `guest-checkout-npe` · linked PROD-4521 · owner #payments-oncall (page now) + Acme CSM; tenant-config-service owner for the flag revert_

**Likely cause.** tenant-config-service v3.2.1 turned on the 'guest-checkout' flag for cohort B (which includes Acme Corp) 13 minutes before symptoms started. This sends Acme's users into the guest-checkout path added in payment-service v4.8.2, which has a known NPE at PaymentService.java:142 because customer.savedPaymentMethod is null for guest checkout (same root cause as PROD-4521). The flag change exposed the bug; the code bug is the underlying cause. No Acme stack trace is attached yet, so confirm the NPE in Acme-tenant logs.
- **mitigate**: Fastest, narrowest fix: revert tenant-config-service to v3.2.0 (or set 'guest-checkout' to off for cohort B / Acme Corp in feature-flags/cohort-b.yaml). Do it before the 07:58Z CTO call. This affects only the cohort that broke, not all tenants. (#payments-oncall with the tenant-config-service owner, risk low) _(needs human)_
- **investigate**: Check that Acme checkouts recover after the flag revert. Confirm the NPE at PaymentService.java:142 in payment-service logs filtered to the Acme tenant. (#payments-oncall, risk none)
- **communicate**: Brief Acme's CSM before 07:58Z: cause found (a feature rollout exposed a checkout bug), mitigation is to revert the rollout for their tenant, and give the expected recovery time. (Incident commander / Acme CSM, risk none) _(needs human)_
- **fix**: Ship the hotfix from the runbook (tracked under PROD-4521): add a null check at PaymentService.java:142 that falls back to the request's paymentMethodToken. Only re-enable 'guest-checkout' for cohort B after it is deployed. (tom.bryce@bts-synthetic.example (payment-service v4.8.2 author), risk medium) _(needs human)_
- **do not**: roll back frontend v12.4.1. It only changed pricing page copy and is unrelated.
- **do not**: bump db.pool.max as a fix. This is tenant-specific, which does not fit a shared pool exhaustion pattern.
- **do not**: enable 'guest-checkout' for more cohorts until the null check at PaymentService.java:142 is deployed.
- Ruled out: frontend v12.4.1 broke checkout (deployed 34 min before onset) (It only changed src/pages/pricing.tsx ('Minor: copy update on pricing page'). It does not touch checkout or payment, and it would not be tenant-specific.); payment-service v4.8.2 alone triggered Acme's outage (It was deployed about 17h (1041 min) before Acme's 07:25Z onset. Acme was only exposed to the guest-checkout path when the cohort-B flag was enabled at 07:12:08Z. v4.8.2 contains the bug; the flag is the trigger.); Stripe outage or DB connection pool exhaustion (The report says only Acme is affected and other customers are not. Both of these would hit all tenants.)
- Evidence: "none of their users can complete checkout as of 07:25 UTC" (issues/PROD-4487.json)

### P2 · PROD-4498 · Login endpoint occasionally returns 502 for ~30s windows
_confidence 0.60 · cluster `auth-db-pool` · owner auth-service on-call_

**Likely cause.** Matches the runbook pattern: intermittent 25-35s 502s on POST /auth/login, upstream timeouts at the load balancer, and no deploys. The usual cause is connection pool exhaustion on the auth-service to users-db link, because the slow bcrypt check holds connections. Not confirmed yet: check that db_pool_idle is 0 during the 502 windows.
- **investigate**: On an auth-service pod, run `curl localhost:9090/metrics | grep db_pool` during or after a 502 window. Check whether db_pool_idle is 0. Also check whether the 502 windows still happen after the v6.0.0 Redis session change. (auth-service on-call, risk none)
- **mitigate**: If confirmed: bump DB_POOL_SIZE in auth-service/config/prod.yaml from 30 to 60 and redeploy. Note that v6.0.0 also changed config/prod.yaml and has no rollback, so edit forward carefully. (auth-service on-call, risk low) _(needs human)_
- **fix**: Long term: move from bcrypt to argon2id (tracked in PROD-4221). (auth-service team, risk medium) _(needs human)_
- **do not**: Don't scale up auth-service pods. More pods drain more of the same database pool.
- **do not**: Don't increase the load balancer timeout. It hides the symptom without fixing the cause.
- **do not**: Don't try to roll back auth-service v6.0.0. It has no rollback (rollback_available=false) and it is not the cause.
- Ruled out: auth-service v6.0.0 (switch session storage to Redis) caused the 502s (It was deployed 2026-05-14T08:15:42Z, about 34h after the issue was opened (2026-05-12T22:14:55Z), so it cannot be the cause. It has no rollback, so watch for any new symptoms since then.); Pod crashes or restarts (The issue says 'Auth service pods show no restarts'.)
- Evidence: "Synthetic monitoring detected 3 separate 502 windows in the last 24 hours on POST /auth/login. Each lasted 25-35 seconds, then resolved itself. No deploys in the relevant time windows." (issues/PROD-4498.json)

### P2 · PROD-4519 · Slow image uploads in mobile app
_confidence 0.55 · cluster `upload-signing-ttl` · owner yuki.tanaka@bts-synthetic.example (signing-service v2.1.4) with mobile/uploads on-call_

**Likely cause.** Partial match only. signing-service v2.1.4 cut the signed-URL TTL (runbook: 3600 down to 300), which fits the runbook's 'uploads stall waiting for signature validation' bug. But symptoms began intermittently around 2026-05-16T09:42Z, about a day BEFORE this deploy. The deploy may explain the change from intermittent to consistent, but not the onset. A CDN path or regional routing issue could explain the earlier intermittent phase.
- **investigate**: Compare upload latency by region (CDN dashboard → Uploads → POST panel). If only one region is bad, file with the CDN vendor. If all regions are bad, it is on our side. Also check whether latency stepped up after 2026-05-17T11:22Z. (mobile/uploads on-call, risk none)
- **mitigate**: If all regions are bad and latency stepped up after the signing-service deploy: set URL_TTL_SECONDS in signing-service/config/prod.yaml back to 3600, or roll back to v2.1.3. The TTL was reduced for a security review, so agree with security first. (yuki.tanaka@bts-synthetic.example + security reviewer, risk medium) _(needs human)_
- **do not**: revert the TTL without security sign-off. It was reduced on purpose for a security review.
- **do not**: treat the signing-service deploy as confirmed root cause. Symptoms began before it.
- Ruled out: auth-service v6.0.0 Redis session change caused slow uploads (It only changed session storage (SessionStore.java, redis.tf). Nothing links it to the upload path, and no runbook names it for this symptom.); signing-service v2.1.4 is the definite root cause (Onset (2026-05-16T09:42Z) is about 26h before the deploy (2026-05-17T11:22Z). That is outside the runbook's 'within 6 hours of a deploy' rule, so at most it made things worse.)
- Evidence: "Started intermittently 2 days ago, now consistent." (issues/PROD-4519.json)

## Not incidents

- PROD-4506 · Add support for parallel batch jobs in worker pool: Move to the engineering backlog as a feature request (WorkerPool max_concurrency setting plus back-pressure). Take it off the incident queue.

## Contract compliance

| Contract | Status | Violations | Warnings |
|---|---|---|---|
| Acme Data Platform Ltd. | violations | data_residency, subprocessors, breach_notification | audit_rights, liability_cap, governing_law |
| Globex Messaging Inc. | compliant | - | - |
| Sirius Storage SDN BHD | violations | data_residency, audit_rights, termination, liability_cap, subprocessors, breach_notification | governing_law |

## Agent actions

- `proposed` issue_update → PROD-4521: severity=P1, link PROD-4487, triage comment
- `needs_human` remediation → PROD-4521: If the hotfix can't ship quickly and errors continue outside cohort B, roll back payment-service to v4.8.1 (rollback available). This removes guest checkout for every tenant, so turn off the 'guest-checkout' flags at the same time.
- `proposed` issue_update → PROD-4487: severity=P1, link PROD-4521, triage comment
- `needs_human` remediation → PROD-4487: Fastest, narrowest fix: revert tenant-config-service to v3.2.0 (or set 'guest-checkout' to off for cohort B / Acme Corp in feature-flags/cohort-b.yaml). Do it before the 07:58Z CTO call. This affects only the cohort that broke, not all tenants.
- `proposed` issue_update → PROD-4498: severity=P2, triage comment
- `needs_human` remediation → PROD-4498: If confirmed: bump DB_POOL_SIZE in auth-service/config/prod.yaml from 30 to 60 and redeploy. Note that v6.0.0 also changed config/prod.yaml and has no rollback, so edit forward carefully.
- `proposed` issue_update → PROD-4519: severity=P2, triage comment
- `needs_human` remediation → PROD-4519: If all regions are bad and latency stepped up after the signing-service deploy: set URL_TTL_SECONDS in signing-service/config/prod.yaml back to 3600, or roll back to v2.1.3. The TTL was reduced for a security review, so agree with security first.
- `proposed` issue_update → PROD-4506: relabel enhancement, no severity
- `proposed` github_issue → compliance: acme-data-platform (3 violations, 3 warnings): one issue per contract
- `proposed` github_issue → compliance: sirius-storage (6 violations, 1 warnings): one issue per contract

_Guardrail: production changes (rollbacks, flag flips, config) are proposed only; a human executes them._
