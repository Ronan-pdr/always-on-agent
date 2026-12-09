# Incident triage — 2026-12-09

Run by `ops-agent` (routine `routines/incident-triage.md`, v2, 2026-12-09T13:43Z). 5 open tickets triaged: 4 incidents, 1 feature request.

> **TL;DR:** Five tickets, three root causes, one feature request in disguise, and every incident is **6–7 months old**. On-call's first question is not "what broke?" but "is anything still broken?"

All 4 incidents are labelled `stale` (opened 203–210 days before this run). The recommendations below assume they are still active: confirm that first.

## Priority queue

| # | Ticket | Severity | Suspected cause | Confidence | Do now | Owner |
|---|---|---|---|---|---|---|
| 1 | PROD-4521 — NPE in PaymentService at checkout | **P0** | `payment-service v4.8.2` regression (guest checkout NPE at `PaymentService.java:142`) | High | Roll back to **v4.8.1**, page #payments-oncall | tom.bryce |
| 2 | PROD-4487 — Acme Corp cannot checkout | **P1** | `tenant-config-service v3.2.1` enabled `guest-checkout` for Acme → same NPE | Medium-high | Roll back to **v3.2.0** (flag off for cohort B), brief CSM | tom.bryce |
| 3 | PROD-4498 — Login 502 windows | **P2** | `auth-service` → `users-db` connection pool exhaustion | Medium | Confirm `db_pool_idle = 0`, then `DB_POOL_SIZE` 30 → 60 (**auth-service has no rollback**) | maya.singh |
| 4 | PROD-4519 — Slow mobile image uploads | **P2** | `signing-service v2.1.4` cut signed-URL TTL (3600 → 300) | Medium | Check latency by region, then restore TTL **with security sign-off** | yuki.tanaka |
| — | PROD-4506 — Parallel batch jobs | none | Feature request, not an incident | — | Moved to platform backlog | priya.shah |

## Deploy ↔ incident correlation

| Deploy | Deployed (UTC) | Linked incident | Gap to symptom start | Verdict |
|---|---|---|---|---|
| payment-service v4.8.2 | 05-19 14:04:11 | PROD-4521 | ≈ 0 min (symptoms "over the last 14 min" at 14:18:23) | **Cause** — changed files match the stack trace |
| tenant-config-service v3.2.1 | 05-20 07:12:08 | PROD-4487 | 13 min (failures from 07:25) | **Cause** — flag targets Acme's cohort |
| frontend v12.4.1 | 05-20 06:50:33 | — | 34 min before PROD-4487 | Red herring — copy change on pricing page only |
| signing-service v2.1.4 | 05-17 11:22:00 | PROD-4519 | ≈ 1 day *after* intermittent onset, before it became consistent | Likely aggravating cause — medium confidence |
| auth-service v6.0.0 | 05-14 08:15:42 | — | 2 days *after* PROD-4498 was opened | Not the cause — but **no rollback available**, keep in mind |

## Details

### 1. PROD-4521 — P0
- Checkout broken in us-east-1 and eu-west-2: p99 800ms → 8.2s, errors +340%, ~2,400 active checkouts.
- `payment-service v4.8.2` ("Add guest checkout support") touched `PaymentService.java` and `PaymentController.java`, which are the two frames in the stack trace. Runbook check #4 identifies line 142 as the known guest-checkout bug (`customer.savedPaymentMethod` is null).
- **Mitigate:** roll back to v4.8.1. **Fix:** null check at line 142, falling back to `paymentMethodToken`.

### 2. PROD-4487 — P1 (linked to PROD-4521)
- Only Acme is affected; failures start 13 min after the `guest-checkout` flag was enabled for cohort B, which includes Acme.
- Most likely the same NPE, reached through the guest-checkout flow. **Verify** the line-142 NPE appears in Acme's requests.
- **Mitigate:** roll back tenant-config-service to v3.2.0. Re-enable the flag only after the PROD-4521 fix ships.
- CSM talking point is in the ticket comment.

### 3. PROD-4498 — P2
- Exact match with runbook `auth-502-windows`. **Do not** scale pods or raise the LB timeout.
- The fix redeploys `auth-service v6.0.0`, which has `rollback_available: false`. Ship it as a config-only change with a backout plan.
- Long-term: argon2id (PROD-4221).

### 4. PROD-4519 — P2
- The runbook's signed-URL TTL bug matches the `signing-service` deploy, but the timeline is not clean: intermittent slowness started about a day before the deploy.
- Check regional latency first. If every region is slow, restore `URL_TTL_SECONDS` to 3600. That value was lowered for a security review, so **security must sign off** before it changes.

### 5. PROD-4506
- Feature request for `WorkerPool` (`max_concurrency` plus back-pressure). No severity; moved to the backlog.

## Open questions
1. **PROD-4521 scope:** P0 assumes all customers, but PROD-4487 (next day) says other customers were fine. Either v4.8.2 was rolled back after the P0, or guest checkout was behind a flag on 05-19. Check the `payment-service` version and flag state on 05-19 14:04–14:18Z. If only one cohort was hit, PROD-4521 is a P1.
2. **PROD-4487 depends on the answer to 1:** if v4.8.2 was already gone on 05-20, the flag alone could not reach the line-142 NPE. Grep Acme's failing requests for `PaymentService.java:142`.
3. **The same number, twice:** "~2,400 active checkouts" (PROD-4521) and "2,400 seats" (PROD-4487, Acme). Check errors by tenant on 05-19.
4. **PROD-4519 timeline:** onset predates the deploy by about a day, and a short TTL should cause failures rather than slowness. Check regional latency on 05-16 and signing calls per upload.
5. **PROD-4498:** pool exhaustion is unconfirmed, and the 502 pattern after the 05-14 Redis switch is unknown.

## Actions the agent did *not* take (need a human)
- No rollbacks executed: production changes stay with on-call.
- No TTL change on signing-service: needs security sign-off.

Score: `python3 scripts/eval.py`: 57/57 correctness checks, 0 rigor warnings (`--strict` passes).
