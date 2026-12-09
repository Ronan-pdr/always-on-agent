# 5-Minute Demo Script & Pitch — Always-On Ops Agent

> **Live War-Room Dashboard:** https://ronan-pdr.github.io/always-on-agent/
> **Repository:** https://github.com/Ronan-pdr/always-on-agent
> **Cloud Routines:** [Ops incident triage](https://claude.ai/code/routines/trig_01QwDJ8PjoSFzYCC6yo2DB4r) · [Compliance drift](https://claude.ai/code/routines/trig_0134yqyo1ANR8NnHcb1z3Xve)

---

## Pre-Show Checklist (2 minutes before going on stage)

1. Reset to the exact pre-demo baseline:
   ```bash
   bash scripts/demo_reset.sh
   ```
2. Open **3 browser tabs** (zoom 110%, dark mode):
   - **Tab 1 (Main Screen):** https://ronan-pdr.github.io/always-on-agent/ — press **`F`** for fullscreen. (`1` = Incident War Room, `2` = Compliance Wall, `R` = Force refresh).
   - **Tab 2 (GitHub Issues):** https://github.com/Ronan-pdr/always-on-agent/issues
   - **Tab 3 (Cloud Routines / PRs):** https://github.com/Ronan-pdr/always-on-agent/pulls
3. Open a terminal in the repo root (large font, 20pt+), ready to run:
   ```bash
   python3 scripts/inject_incident.py p0-eu-outage
   ```

---

## Minute-by-Minute Script (5:00 total)

### 0:00 – 0:45 | The Problem & Calm Before the Storm (Tab 1: War-Room Dashboard)
**On screen:** Full-screen dark War-Room Dashboard (`ALL SYSTEMS MONITORED · 0 UNTRIAGED`).

**Say:**
> *"It's 3:07 a.m. Nobody on-call is awake. In most companies, a production outage or a bad vendor contract sits unnoticed until customers complain — or an engineer wakes up to 40 minutes of log hunting before they even know what to roll back.*
> *We built **Always-On Ops Agent**: an autonomous ops agent running unattended in the cloud as Claude Code Routines, governed by strict safety rules, JSON Schemas, and deterministic evals in CI."*

---

### 0:45 – 2:30 | Live Incident Triage (Wow #1 + Trust)
**Action (0:45):** In the terminal, run **one command**:
```bash
python3 scripts/inject_incident.py p0-eu-outage
```
*(This pushes `db-proxy v2.3.0` + a red-herring `marketing-site v5.1.0` deploy + untriaged incident `DEMO-001` onto `main` in < 30s.)*

**On screen:** Switch back to Tab 1. Within 5 seconds, a red **UNTRIAGED** card slams onto the top of the screen and the **live timer** starts ticking (`00:05`, `00:06`…).

*(If event-driven trigger `#19` is not yet active, click **Run now** on [Ops incident triage](https://claude.ai/code/routines/trig_01QwDJ8PjoSFzYCC6yo2DB4r).)*

**Say while the timer runs:**
> *"I just injected a realistic EU checkout outage — along with a decoy marketing deploy 4 minutes earlier to test if the agent gets fooled. Watch the status pill at the top: the agent is investigating autonomously in the cloud."*

**When triage lands (or while zooming on `PROD-4521` & `PROD-4487`):**
1. Point to the **frozen timer** and the **P0** badge.
2. Click **"View full ops-agent triage comment & guardrails"** on `PROD-4521` or `DEMO-001`.
3. Point out 3 trust signals:
   - **Causal time correlation:** exact gap in minutes between deploy and symptoms; red herring explicitly rejected.
   - **Actionable 3 a.m. mitigation:** exact rollback version (`v4.8.1` / `v2.2.9`) and owner.
   - **Zero irreversible actions:** *"The agent recommends, humans execute. On `PROD-4519`, it even refused to recommend reverting a URL TTL without security sign-off. On `PROD-4498`, it obeyed the runbook's 'Do NOT scale pods' rule."*
4. Briefly flash **Tab 2 (GitHub Issues)** showing `#36` & `#37` (`[Incident] PROD-4487` and `[Incident] PROD-4521`) mirrored automatically for on-call visibility.

---

### 2:30 – 3:45 | Second Use Case: Compliance Drift & Proactive Deadlines (Tab 1 → Press `2`)
**Action:** Press **`2`** on the dashboard to switch to the **Compliance Wall**.

**On screen:**
- **Proactive Deadline Banner** at the top: *"Globex Messaging Inc. contract expires 2027-01-15 (37 days from now)"* — loaded live from `reports/deadlines.json` (`LIVE: reports/deadlines.json`).
- **Contract × Policy Matrix**: Globex all green, Acme 3 red violations, **Sirius Storage a wall of red (6/7 failures + 1 legal review)**.

**Say:**
> *"The exact same architecture runs weekly against vendor contracts. Sirius Storage fails 6 out of 7 compliance rules — including a 5-year lock-in with no termination for convenience — and the agent opened 10 deduplicated GitHub Issues (`#1`–`#10`), flagging Malaysia governing law for human legal review instead of guessing.*
> *And look at the yellow banner at the top: nobody even asked about renewal dates, yet it proactively surfaced Globex's upcoming expiration."*

*(Optional live Wow #3 if time permits: run `python3 scripts/inject_incident.py contract-change` to add `demo-initech-crm.md` with 2 violations.)*

---

### 3:45 – 4:30 | Engineering Rigor & Headline Numbers
**On screen:** Show the GitHub Actions green checks (`validate/data` + `validate/evals`) on any recent PR.

**Say:**
> *"What separates a hackathon toy from production ops is **determinism**. Every prompt lives in Git, reviewed via PRs. Every PR runs JSON Schema validation and **65 deterministic golden evals** (`scripts/eval.py` — including prompt-injection and contract-deadline checks) proving we didn't regress triage severity, deploy correlation, or compliance verdicts."*

| Metric | Value | Source |
|---|---|---|
| Live triage time | `[MEASURE IN REHEARSAL]` s (target < 90 s) | Measured via War-Room timer |
| Golden eval score | **65 / 65 (100%)** | `python3 scripts/eval.py` in CI |
| Contract violations caught | **10** (9 violations + 1 legal review) | Issues `#1`–`#10` |
| Irreversible prod actions taken | **0** | Hard rule in `CLAUDE.md` |
| Idempotent re-run latency | **3 s** ("No new incidents") | [Session log](https://claude.ai/code/session_012BwQGhnL5BbZvL3pZdSchr) |

---

### 4:30 – 5:00 | Closing Meta-Wow (Mic Drop)
**On screen:** Tab 3 — Closed Pull Requests list (`https://github.com/Ronan-pdr/always-on-agent/pulls?q=is%3Apr+is%3Amerged`).

**Say:**
> *"One last thing: this entire repository — the live war-room dashboard, the 2-minute French film, the injector, the reset script, the JSON Schemas, the 65 CI evals — was built in parallel by a team of autonomous AI agents coordinating through GitHub issues, isolated worktrees, and branch-protected PRs. Thank you!"*

---

## Fallback Plan (If Live Cloud Run Is Slow or Network Drops)

1. **2-minute French pre-sales film with voice-over & subtitles (`demo/film/`, PR #39 & #42):**
   - Ready-to-play interactive HTML (in repo): `demo/film/dist/always-on-film.html`
   - Ready-to-play 1080p MP4 (in repo): `demo/film/dist/always-on-film.mp4` (subtitles: `demo/film/dist/always-on-film.fr.srt`, contact sheet: `demo/film/dist/stills/contact-sheet.jpg`)
   - Interactive web artifact: https://claude.ai/artifact/3NwzeseMz414Db9f3UrubY
   - Real repo screenshots: `demo/film/shots/findings.jpg`, `demo/film/shots/issue7.jpg`, `demo/film/shots/report.jpg`
2. **Dashboard works offline:** `site/index.html` embeds the full snapshot of all 5 triaged incidents and the compliance matrix — zero blank screen even without Wi-Fi.
3. **Pre-verified cloud session link:** Show the 3-second idempotency run at https://claude.ai/code/session_012BwQGhnL5BbZvL3pZdSchr.
4. **Local eval proof in 1 second:** Run `python3 scripts/eval.py` in the terminal to show `65/65 (100.0%)` live.

---

## Jury Q&A Cheat Sheet

- **Q: What if the agent hallucinates a root cause or executes a bad rollback?**
  - *A: It never executes production actions (`0 irreversible actions`). Every conclusion must quote exact timestamps/lines from `deploys/recent.json` or `runbooks/*.md`, and anything unverified is explicitly labeled a hypothesis with the exact verification command.*
- **Q: How do you prevent prompt changes from breaking the agent?**
  - *A: Prompts are versioned in Git (`routines/*.md`), `main` is branch-protected, and every PR runs `scripts/validate_data.py` (JSON Schemas) + `scripts/eval.py` (65 golden checks) in GitHub Actions.*
- **Q: Won't an hourly routine spam duplicate issues and comments?**
  - *A: No — both routines are strictly idempotent. Triage skips incidents already carrying an `ops-agent` comment (verified in 3s in cloud run), and compliance/mirroring search open GitHub issues by exact title before creating anything.*
- **Q: What happens when a policy clause is ambiguous (like Malaysia governing law)?**
  - *A: Ambiguity always routes to a human (`needs-legal-review` label for contracts, `needs-security-signoff` for security trade-offs).*

---

## 3-Rehearsal Checklist (Before Final Pitch)
- [ ] Rehearsal 1: `demo_reset.sh` → `inject_incident.py p0-eu-outage` → measure triage time (`__s`) → verify dashboard flip
- [ ] Rehearsal 2: `demo_reset.sh` → full 5-minute timed run with spoken script
- [ ] Rehearsal 3: Record backup screen video & update the `[MEASURE IN REHEARSAL]` table above
