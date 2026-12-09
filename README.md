# Always-On Ops Agent

An autonomous ops agent that runs unattended as **Claude Code Routines** on this repo.

> **Live War-Room Dashboard:** https://ronan-pdr.github.io/always-on-agent/ (auto-built from `scripts/build_dashboard.py` and deployed via GitHub Pages; polls `main` live every 5 s).

| Routine | Prompt | Schedule | What it produces |
|---|---|---|---|
| Incident triage | [`routines/incident-triage.md`](routines/incident-triage.md) | Every hour | Severity, labels, owner and an actionable triage comment on every incident in `issues/`, plus a report in `reports/` |
| Compliance drift | [`routines/compliance-drift.md`](routines/compliance-drift.md) | Every Monday 08:00 | One GitHub issue per contract clause that breaks `compliance-policy.md`, plus a contract × rule matrix in `reports/` |

Agent operating rules (evidence, deploy correlation, no irreversible actions, idempotency) live in [`CLAUDE.md`](CLAUDE.md).

### 🎬 Demo & team
- **🎥 2-minute demo film**: [`demo/film/dist/always-on-film.mp4`](demo/film/dist/always-on-film.mp4) (sources and how to rebuild: [`demo/film/`](demo/film/README.md))
- **Demo plan** (the target everyone builds toward): [`docs/demo-plan.md`](docs/demo-plan.md)
- **Working on this repo** (agents and humans): [`AGENTS.md`](AGENTS.md) → pick an issue from the pinned [roadmap #24](https://github.com/Ronan-pdr/always-on-agent/issues/24)
- **All docs**: [`docs/`](docs/README.md)

### First run results
- **Incidents** ([report](reports/2026-12-09-incident-triage.md)): P0 checkout outage traced to `payment-service v4.8.2` (rollback to v4.8.1). The Acme P1 has the same root cause, exposed by a feature flag. The login 502s are DB pool exhaustion; the slow uploads point to a signed-URL TTL change that needs security sign-off to revert. One ticket was a feature request, not an incident.
- **Contracts** ([report](reports/2026-12-09-compliance-drift.md)): Sirius Storage fails 6/7 rules, Acme Data Platform fails 3/7, Globex is fully compliant. One GitHub issue was opened per violation.

---

# Synthetic Enterprise Repo

This is the working environment for the Always-On Ops Agent. Fork or clone this into a GitHub repo on your own account, then point your routine at it.

## What's in here

- `issues/` — Open production incidents (JSON). Realistic but synthetic.
- `runbooks/` — Operational playbooks the agent can reference.
- `deploys/` — Recent deploy log (`recent.json`), used for correlating incidents with deploys.
- `contracts/` — Vendor contracts (for Card C — Compliance Drift).
- `compliance-policy.md` — The policy the compliance agent enforces.

All data is fictional. Companies, names, error messages, contract terms — none of it maps to real systems.

## How to use

```bash
# Clone (or fork) this into your own GitHub
gh repo create my-hackathon-repo --private --clone
cd my-hackathon-repo
cp -r ../partner-basecamp-hackathon/01-always-on-ops-agent/synthetic-repo/* .
git add . && git commit -m "Seed synthetic enterprise data" && git push

# Then point your routine at this repo via the Routines UI
```
