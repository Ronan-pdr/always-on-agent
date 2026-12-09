#!/usr/bin/env python3
"""Build the Always-On Ops Agent War-Room Dashboard (site/index.html).

Stdlib only — no external dependencies required.
Reads:
  - issues/*.json
  - deploys/recent.json
  - latest reports/*-compliance-drift.md
  - reports/deadlines.json (optional, falls back to built-in contract deadlines)
Writes:
  - site/index.html (self-contained dark war-room UI with live 5s GitHub API polling)
"""
from __future__ import annotations

import json
import pathlib
import re
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"
REPO_SLUG = "Ronan-pdr/always-on-agent"

DEFAULT_DEADLINES = [
    {
        "vendor": "Globex Messaging Inc.",
        "contract_file": "contracts/globex-messaging.md",
        "term_end": "2027-01-15",
        "notice_deadline": "2027-01-15",
        "auto_renew": False,
        "note": "12-month term with no auto-renewal clause — decide renew/replace now.",
    },
    {
        "vendor": "Acme Data Platform Ltd.",
        "contract_file": "contracts/acme-data-platform.md",
        "term_end": "2028-09-01",
        "notice_deadline": "2028-05-04",
        "auto_renew": True,
        "note": "Non-renewal notice >= 120 days before term end.",
    },
    {
        "vendor": "Sirius Storage SDN BHD",
        "contract_file": "contracts/sirius-storage.md",
        "term_end": "2030-11-12",
        "notice_deadline": "2029-11-12",
        "auto_renew": True,
        "note": "5-year lock-in; non-renewal notice >= 365 days before term end.",
    },
]


def load_incidents() -> list[dict]:
    items = []
    for path in sorted((ROOT / "issues").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append(data)
        except (OSError, json.JSONDecodeError):
            continue
    return items


def load_deploys() -> list[dict]:
    path = ROOT / "deploys" / "recent.json"
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("deploys", [])
    except (OSError, json.JSONDecodeError):
        return []


def parse_compliance_matrix(md_text: str) -> dict:
    """Parse the markdown matrix table from reports/*-compliance-drift.md."""
    vendors: list[str] = []
    rows: list[dict] = []
    in_matrix = False
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if line.startswith("## Matrix"):
            in_matrix = True
            continue
        if in_matrix and line.startswith("## "):
            break
        if not in_matrix or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells:
            continue
        if all(set(c) <= {"-", ":"} for c in cells):
            continue
        if cells[0].lower() == "rule":
            vendors = cells[1:]
            continue
        if cells[0].startswith("**Violations"):
            continue
        if vendors and len(cells) >= len(vendors) + 1:
            rule = cells[0]
            verdicts = {}
            for idx, v in enumerate(vendors):
                cell = cells[idx + 1]
                if "✅" in cell:
                    status = "compliant"
                elif "❌" in cell:
                    status = "violation"
                elif "⚠" in cell:
                    status = "watch"
                elif "⚖" in cell:
                    status = "legal"
                else:
                    status = "unknown"
                verdicts[v] = {"status": status, "label": cell}
            rows.append({"rule": rule, "verdicts": verdicts})
    return {"vendors": vendors, "rows": rows}


def load_latest_compliance() -> dict:
    reports = sorted((ROOT / "reports").glob("*-compliance-drift.md"))
    if not reports:
        return {"report_name": None, "vendors": [], "rows": []}
    latest = reports[-1]
    parsed = parse_compliance_matrix(latest.read_text(encoding="utf-8"))
    parsed["report_name"] = latest.name
    return parsed


def normalize_deadlines_payload(data: object) -> list[dict] | None:
    """Normalize #21's reports/deadlines.json (`contracts[]`) or legacy `deadlines[]`."""
    raw_items = None
    if isinstance(data, dict) and isinstance(data.get("contracts"), list):
        raw_items = data["contracts"]
    elif isinstance(data, dict) and isinstance(data.get("deadlines"), list):
        raw_items = data["deadlines"]
    elif isinstance(data, list):
        raw_items = data
    if raw_items is None:
        return None

    normalized: list[dict] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        nd = item.get("next_deadline") if isinstance(item.get("next_deadline"), dict) else {}
        normalized.append({
            "vendor": item.get("vendor") or item.get("contract") or "Unknown vendor",
            "contract_file": item.get("contract_file") or item.get("contract") or "",
            "term_end": item.get("current_term_end") or item.get("term_end") or "",
            "notice_deadline": nd.get("date") or item.get("notice_deadline") or item.get("current_term_end") or item.get("term_end") or "",
            "days_left": nd.get("days_left"),
            "kind": nd.get("kind") or "",
            "alert": bool(item.get("alert", False)),
            "note": nd.get("action") or item.get("note") or "",
        })
    return normalized


def load_deadlines() -> tuple[list[dict], str]:
    path = ROOT / "reports" / "deadlines.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            parsed = normalize_deadlines_payload(data)
            if parsed is not None:
                return parsed, "reports/deadlines.json"
        except (OSError, json.JSONDecodeError):
            pass
    return DEFAULT_DEADLINES, "fallback"


def build_snapshot() -> dict:
    deadlines, deadlines_source = load_deadlines()
    return {
        "repo": REPO_SLUG,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "incidents": load_incidents(),
        "deploys": load_deploys(),
        "compliance": load_latest_compliance(),
        "deadlines": deadlines,
        "deadlines_source": deadlines_source,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Always-On Ops Agent — War-Room Dashboard</title>
  <style>
    :root {
      --bg: #070b14;
      --bg-panel: #0e1525;
      --bg-card: #121c30;
      --bg-card-hover: #17233b;
      --border: #1e2d4a;
      --text: #eef3ff;
      --muted: #8b9dc3;
      --p0: #ff3355;
      --p0-bg: rgba(255, 51, 85, 0.14);
      --p1: #ff8c1a;
      --p1-bg: rgba(255, 140, 26, 0.14);
      --p2: #f5c400;
      --p2-bg: rgba(245, 196, 0, 0.12);
      --p3: #38bdf8;
      --p3-bg: rgba(56, 189, 248, 0.12);
      --ok: #10b981;
      --ok-bg: rgba(16, 185, 129, 0.14);
      --legal: #a78bfa;
      --legal-bg: rgba(167, 139, 250, 0.16);
      --untriaged: #ff1e42;
      --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
      --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      background: radial-gradient(circle at 15% 0%, #101b33 0%, var(--bg) 55%);
      color: var(--text);
      font-family: var(--font-sans);
      min-height: 100vh;
      line-height: 1.45;
      overflow-x: hidden;
    }

    .topbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 16px 28px;
      border-bottom: 1px solid var(--border);
      background: rgba(7, 11, 20, 0.9);
      backdrop-filter: blur(12px);
      position: sticky;
      top: 0;
      z-index: 20;
      gap: 16px;
      flex-wrap: wrap;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 14px;
    }

    .live-dot {
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: var(--ok);
      box-shadow: 0 0 12px var(--ok);
      animation: pulse-ok 2s infinite;
      flex-shrink: 0;
    }
    .live-dot.investigating {
      background: var(--p1);
      box-shadow: 0 0 16px var(--p1);
      animation: pulse-fast 0.8s infinite;
    }
    .live-dot.alert {
      background: var(--p0);
      box-shadow: 0 0 18px var(--p0);
      animation: pulse-fast 0.6s infinite;
    }

    @keyframes pulse-ok {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.55; transform: scale(0.88); }
    }
    @keyframes pulse-fast {
      0%, 100% { opacity: 1; transform: scale(1.15); }
      50% { opacity: 0.4; transform: scale(0.85); }
    }
    @keyframes slam-in {
      0% { opacity: 0; transform: translateY(-24px) scale(0.97); }
      65% { opacity: 1; transform: translateY(3px) scale(1.01); }
      100% { opacity: 1; transform: translateY(0) scale(1); }
    }
    @keyframes card-flip {
      0% { transform: scale(1.02); box-shadow: 0 0 36px rgba(16, 185, 129, 0.55); }
      100% { transform: scale(1); box-shadow: none; }
    }

    .brand h1 {
      font-size: 20px;
      font-weight: 800;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .brand .subtitle {
      font-size: 12px;
      color: var(--muted);
      font-family: var(--font-mono);
    }

    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 8px 16px;
      border-radius: 999px;
      font-family: var(--font-mono);
      font-size: 13px;
      font-weight: 700;
      letter-spacing: 0.05em;
      border: 1px solid var(--border);
      background: var(--bg-panel);
      color: var(--ok);
    }
    .status-pill.investigating {
      border-color: var(--p1);
      background: var(--p1-bg);
      color: var(--p1);
    }
    .status-pill.alert {
      border-color: var(--p0);
      background: var(--p0-bg);
      color: var(--p0);
    }

    .controls {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .tab-btn, .action-btn {
      background: var(--bg-panel);
      color: var(--muted);
      border: 1px solid var(--border);
      padding: 8px 16px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      transition: all 0.15s ease;
      font-family: var(--font-sans);
    }
    .tab-btn:hover, .action-btn:hover {
      border-color: #3b5587;
      color: var(--text);
    }
    .tab-btn.active {
      background: #1d3258;
      border-color: #4f7cff;
      color: #ffffff;
    }

    main {
      max-width: 1480px;
      margin: 0 auto;
      padding: 24px 28px 64px;
    }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }

    .kpi-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
    }
    .kpi-label {
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
      font-weight: 700;
      margin-bottom: 6px;
    }
    .kpi-value {
      font-size: 48px;
      font-weight: 900;
      font-family: var(--font-mono);
      line-height: 1.05;
    }
    .kpi-sub {
      font-size: 12px;
      color: var(--muted);
      margin-top: 6px;
    }

    .banner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 14px 20px;
      border-radius: 12px;
      margin-bottom: 22px;
      border: 1px solid rgba(245, 196, 0, 0.45);
      background: rgba(245, 196, 0, 0.09);
      color: #ffe885;
      font-weight: 600;
      flex-wrap: wrap;
    }
    .banner strong { color: #ffffff; }
    .banner .tag {
      font-family: var(--font-mono);
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 6px;
      background: rgba(245, 196, 0, 0.2);
      border: 1px solid rgba(245, 196, 0, 0.5);
      text-transform: uppercase;
    }

    .section-header {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      margin-bottom: 14px;
      gap: 12px;
      flex-wrap: wrap;
    }
    .section-header h2 {
      font-size: 16px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
    }
    .meta-hint {
      font-size: 12px;
      font-family: var(--font-mono);
      color: var(--muted);
    }

    .incident-list {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    .incident-card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-left: 6px solid var(--muted);
      border-radius: 14px;
      padding: 20px 24px;
      display: grid;
      grid-template-columns: 160px 1fr auto;
      gap: 20px;
      align-items: center;
      transition: background 0.15s ease, border-color 0.25s ease;
    }
    .incident-card:hover { background: var(--bg-card-hover); }
    .incident-card.sev-P0 { border-left-color: var(--p0); }
    .incident-card.sev-P1 { border-left-color: var(--p1); }
    .incident-card.sev-P2 { border-left-color: var(--p2); }
    .incident-card.sev-P3 { border-left-color: var(--p3); }
    .incident-card.sev-NONE { border-left-color: #475569; opacity: 0.82; }
    .incident-card.sev-UNTRIAGED {
      border-color: var(--untriaged);
      border-left-width: 8px;
      background: linear-gradient(90deg, rgba(255, 30, 66, 0.16), var(--bg-card) 40%);
      animation: slam-in 0.45s cubic-bezier(0.2, 0.9, 0.3, 1);
    }
    .incident-card.just-triaged {
      animation: card-flip 0.9s ease-out;
    }

    .sev-col {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 6px;
    }
    .sev-badge {
      font-family: var(--font-mono);
      font-size: 52px;
      font-weight: 900;
      line-height: 1;
      letter-spacing: -0.02em;
    }
    .sev-badge.P0 { color: var(--p0); }
    .sev-badge.P1 { color: var(--p1); }
    .sev-badge.P2 { color: var(--p2); }
    .sev-badge.P3 { color: var(--p3); }
    .sev-badge.NONE { color: var(--muted); font-size: 28px; }
    .sev-badge.UNTRIAGED {
      color: var(--untriaged);
      font-size: 24px;
      letter-spacing: 0.04em;
    }

    .inc-id {
      font-family: var(--font-mono);
      font-size: 13px;
      color: var(--muted);
      font-weight: 700;
    }

    .inc-title {
      font-size: 21px;
      font-weight: 800;
      margin-bottom: 8px;
      color: #ffffff;
    }

    .inc-summary {
      font-size: 14px;
      color: #cbd7f0;
      margin-bottom: 10px;
    }

    .inc-mitigation {
      font-family: var(--font-mono);
      font-size: 13px;
      padding: 8px 12px;
      border-radius: 8px;
      background: rgba(16, 185, 129, 0.1);
      border: 1px solid rgba(16, 185, 129, 0.35);
      color: #6ee7b7;
      margin-bottom: 10px;
      display: inline-block;
    }

    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .chip {
      font-family: var(--font-mono);
      font-size: 11px;
      padding: 3px 8px;
      border-radius: 6px;
      background: rgba(139, 157, 195, 0.12);
      border: 1px solid var(--border);
      color: #c5d4f5;
    }
    .chip.conf-high { border-color: var(--ok); color: #6ee7b7; background: var(--ok-bg); }
    .chip.conf-med { border-color: var(--p2); color: #fde68a; background: var(--p2-bg); }
    .chip.owner { border-color: #4f7cff; color: #bfdbfe; }

    .timer-col {
      text-align: right;
      min-width: 170px;
    }
    .timer-big {
      font-family: var(--font-mono);
      font-size: 48px;
      font-weight: 900;
      line-height: 1;
      color: var(--untriaged);
    }
    .timer-big.frozen {
      color: var(--ok);
      font-size: 32px;
    }
    .timer-label {
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
      margin-top: 6px;
      font-family: var(--font-mono);
    }

    details.full-triage {
      margin-top: 10px;
      font-size: 13px;
      color: var(--muted);
    }
    details.full-triage summary {
      cursor: pointer;
      color: #8ab4ff;
      font-weight: 600;
      user-select: none;
    }
    details.full-triage pre {
      margin-top: 8px;
      padding: 12px;
      background: #080d18;
      border: 1px solid var(--border);
      border-radius: 8px;
      white-space: pre-wrap;
      font-family: var(--font-mono);
      font-size: 12px;
      color: #d6e2ff;
      max-height: 300px;
      overflow-y: auto;
    }

    .guardrails {
      margin-top: 28px;
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 22px;
    }
    .guardrails h3 {
      font-size: 14px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--ok);
      margin-bottom: 10px;
    }
    .guardrails ul {
      list-style: none;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 10px;
    }
    .guardrails li {
      font-size: 13px;
      color: #cbd7f0;
      padding: 10px 12px;
      border-radius: 8px;
      background: rgba(16, 185, 129, 0.07);
      border: 1px solid rgba(16, 185, 129, 0.22);
    }

    /* Compliance Matrix */
    .matrix-wrap {
      overflow-x: auto;
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      margin-bottom: 24px;
    }
    table.matrix {
      width: 100%;
      border-collapse: collapse;
      min-width: 680px;
    }
    table.matrix th, table.matrix td {
      padding: 16px 18px;
      border-bottom: 1px solid var(--border);
      text-align: left;
    }
    table.matrix th {
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      background: rgba(255, 255, 255, 0.02);
    }
    table.matrix td.rule-cell {
      font-weight: 700;
      color: #ffffff;
    }
    .cell-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border-radius: 8px;
      font-family: var(--font-mono);
      font-size: 13px;
      font-weight: 800;
    }
    .cell-pill.compliant { background: var(--ok-bg); color: var(--ok); border: 1px solid rgba(16,185,129,0.4); }
    .cell-pill.violation { background: var(--p0-bg); color: var(--p0); border: 1px solid rgba(255,51,85,0.45); }
    .cell-pill.watch { background: var(--p2-bg); color: var(--p2); border: 1px solid rgba(245,196,0,0.45); }
    .cell-pill.legal { background: var(--legal-bg); color: var(--legal); border: 1px solid rgba(167,139,250,0.45); }

    .issues-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
      gap: 12px;
    }
    .gh-issue {
      display: block;
      text-decoration: none;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      color: var(--text);
      transition: border-color 0.15s ease;
    }
    .gh-issue:hover { border-color: #4f7cff; }
    .gh-issue .num { font-family: var(--font-mono); color: var(--muted); font-size: 12px; }
    .gh-issue .title { font-weight: 700; font-size: 14px; margin: 4px 0 8px; }

    .hidden { display: none !important; }

    @media (max-width: 900px) {
      .incident-card { grid-template-columns: 1fr; }
      .timer-col { text-align: left; }
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div id="liveDot" class="live-dot"></div>
      <div>
        <h1>Always-On Ops Agent</h1>
        <div class="subtitle" id="clockLine">WAR ROOM · LIVE POLL 5s · Ronan-pdr/always-on-agent</div>
      </div>
    </div>

    <div id="statusPill" class="status-pill">ALL SYSTEMS MONITORED</div>

    <div class="controls">
      <button id="tabIncidents" class="tab-btn active" onclick="switchTab('incidents')">1 · Incident War Room</button>
      <button id="tabCompliance" class="tab-btn" onclick="switchTab('compliance')">2 · Compliance Wall</button>
      <button class="action-btn" onclick="pollNow()">↻ Refresh</button>
      <button class="action-btn" onclick="toggleFullscreen()">⛶ Fullscreen</button>
    </div>
  </header>

  <main>
    <div id="deadlineBanner" class="banner hidden"></div>

    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Active P0 / P1</div>
        <div class="kpi-value" id="kpiCritical" style="color: var(--p0);">—</div>
        <div class="kpi-sub" id="kpiCriticalSub">Incidents requiring immediate action</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Untriaged Queue</div>
        <div class="kpi-value" id="kpiUntriaged" style="color: var(--ok);">0</div>
        <div class="kpi-sub">Target triage time &lt; 90s</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Compliance Violations</div>
        <div class="kpi-value" id="kpiViolations" style="color: var(--p1);">—</div>
        <div class="kpi-sub" id="kpiViolationsSub">Tracked as GitHub Issues</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Irreversible Prod Actions</div>
        <div class="kpi-value" style="color: var(--ok);">0</div>
        <div class="kpi-sub">Agent recommends · Humans execute</div>
      </div>
    </section>

    <!-- VIEW 1: INCIDENT WAR ROOM -->
    <div id="viewIncidents">
      <div class="section-header">
        <h2>Priority Incident Queue</h2>
        <div class="meta-hint" id="pollMeta">Snapshot loaded · waiting for first live poll…</div>
      </div>
      <div id="incidentList" class="incident-list"></div>

      <div class="guardrails">
        <h3>Safety Guardrails — Actions Intentionally NOT Taken</h3>
        <ul>
          <li><strong>No automated rollbacks:</strong> Rollback commands are verified against <code>deploys/recent.json</code> and handed to on-call.</li>
          <li><strong>Security sign-off enforced:</strong> Reverts touching security controls (e.g. signed-URL TTL) explicitly require security approval.</li>
          <li><strong>Runbook "Do NOT" rules respected:</strong> Prevents harmful knee-jerk actions like scaling auth pods during DB pool exhaustion.</li>
          <li><strong>Idempotent by design:</strong> Re-running on already-triaged tickets produces zero duplicate comments or issues.</li>
        </ul>
      </div>
    </div>

    <!-- VIEW 2: COMPLIANCE WALL -->
    <div id="viewCompliance" class="hidden">
      <div class="section-header">
        <h2>Contract × Policy Compliance Matrix</h2>
        <div class="meta-hint" id="complianceMeta"></div>
      </div>
      <div class="matrix-wrap">
        <table class="matrix" id="complianceTable"></table>
      </div>

      <div class="section-header">
        <h2>Open Compliance &amp; Incident GitHub Issues</h2>
        <div class="meta-hint" id="ghIssuesMeta">Live from GitHub API</div>
      </div>
      <div id="ghIssuesGrid" class="issues-grid"></div>
    </div>
  </main>

  <script>
    const SNAPSHOT = __SNAPSHOT_JSON__;
    const REPO = SNAPSHOT.repo || "Ronan-pdr/always-on-agent";
    const POLL_INTERVAL_MS = 5000;

    let state = {
      incidents: SNAPSHOT.incidents || [],
      compliance: SNAPSHOT.compliance || { vendors: [], rows: [] },
      deadlines: SNAPSHOT.deadlines || [],
      deadlinesSource: SNAPSHOT.deadlines_source || "fallback",
      openPrs: [],
      ghIssues: [],
      lastPoll: null,
      pollError: null,
      untriagedSeenAt: {},   // id -> epoch ms when first seen untriaged
      triagedDuration: {},   // id -> seconds from untriaged to triaged
      justTriaged: new Set(),
      knownUntriaged: new Set(),
    };

    const SEV_ORDER = { UNTRIAGED: 0, P0: 1, P1: 2, P2: 3, P3: 4, NONE: 5 };

    function getAgentComment(inc) {
      return (inc.comments || []).find(c => c.author === "ops-agent") || null;
    }

    function isUntriaged(inc) {
      return inc.status === "open" && !getAgentComment(inc);
    }

    function effectiveSeverity(inc) {
      if (isUntriaged(inc)) return "UNTRIAGED";
      return inc.severity || "NONE";
    }

    function extractField(body, label) {
      if (!body) return "";
      const re = new RegExp("\\*\\*" + label + ":\\*\\*\\s*([^\\n]+)", "i");
      const m = body.match(re);
      return m ? m[1].replace(/\*\*/g, "").trim() : "";
    }

    function extractConfidence(body) {
      if (!body) return "";
      const m = body.match(/confidence\s+(HIGH|MEDIUM-HIGH|MEDIUM|LOW)/i);
      return m ? m[1].toUpperCase() : "";
    }

    function escapeHtml(str) {
      return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function formatElapsed(sec) {
      const s = Math.max(0, Math.floor(sec));
      const mm = String(Math.floor(s / 60)).padStart(2, "0");
      const ss = String(s % 60).padStart(2, "0");
      return `${mm}:${ss}`;
    }

    function computeDaysUntil(isoDate) {
      const target = new Date(isoDate + "T00:00:00Z").getTime();
      const now = Date.now();
      return Math.ceil((target - now) / (1000 * 60 * 60 * 24));
    }

    function normalizeDeadlinesPayload(dl) {
      const raw = (dl && Array.isArray(dl.contracts)) ? dl.contracts
        : (dl && Array.isArray(dl.deadlines)) ? dl.deadlines
        : Array.isArray(dl) ? dl : null;
      if (!raw) return null;
      return raw.map(item => {
        const nd = (item && typeof item.next_deadline === "object" && item.next_deadline) || {};
        return {
          vendor: item.vendor || item.contract || "Unknown vendor",
          term_end: item.current_term_end || item.term_end || "",
          notice_deadline: nd.date || item.notice_deadline || item.current_term_end || item.term_end || "",
          days_left: typeof nd.days_left === "number" ? nd.days_left : null,
          kind: nd.kind || "",
          alert: Boolean(item.alert),
          note: nd.action || item.note || "",
        };
      });
    }

    function renderDeadlineBanner() {
      const el = document.getElementById("deadlineBanner");
      if (!state.deadlines || state.deadlines.length === 0) {
        el.classList.add("hidden");
        return;
      }
      const sorted = [...state.deadlines].sort((a, b) => {
        if (Boolean(b.alert) !== Boolean(a.alert)) return b.alert ? 1 : -1;
        return (a.notice_deadline || a.term_end || "").localeCompare(b.notice_deadline || b.term_end || "");
      });
      const next = sorted[0];
      const dateStr = next.notice_deadline || next.term_end;
      const days = typeof next.days_left === "number" ? next.days_left : computeDaysUntil(dateStr);
      const isFallback = state.deadlinesSource !== "reports/deadlines.json";
      const sourceBadge = isFallback
        ? `<span class="tag" style="border-color: var(--p1); color: var(--p1);">FALLBACK DATA</span>`
        : `<span class="tag" style="border-color: var(--ok); color: var(--ok);">LIVE: reports/deadlines.json</span>`;
      el.classList.remove("hidden");
      el.innerHTML = `
        <div>
          <span class="tag">Proactive Deadline Watch</span>
          &nbsp;${sourceBadge}
          &nbsp;<strong>${escapeHtml(next.vendor)}</strong> contract expires <strong>${escapeHtml(dateStr)}</strong>
          (${days >= 0 ? days + " days from now" : Math.abs(days) + " days overdue"}) — ${escapeHtml(next.note || "")}
        </div>
        <div class="meta-hint">${state.deadlines.length} contracts tracked</div>
      `;
    }

    function renderStatusAndKpis() {
      const untriaged = state.incidents.filter(isUntriaged);
      const p0p1 = state.incidents.filter(i => ["P0", "P1"].includes(i.severity) && !isUntriaged(i));
      const routinePrs = state.openPrs.filter(pr =>
        /routine|ops-agent|triage|compliance|claude/i.test((pr.head && pr.head.ref) + " " + pr.title)
      );

      document.getElementById("kpiCritical").textContent = p0p1.length;
      document.getElementById("kpiUntriaged").textContent = untriaged.length;
      document.getElementById("kpiUntriaged").style.color = untriaged.length > 0 ? "var(--p0)" : "var(--ok)";

      let violations = 0;
      let legal = 0;
      (state.compliance.rows || []).forEach(r => {
        Object.values(r.verdicts || {}).forEach(v => {
          if (v.status === "violation") violations++;
          if (v.status === "legal") legal++;
        });
      });
      document.getElementById("kpiViolations").textContent = violations;
      document.getElementById("kpiViolationsSub").textContent =
        `${violations} violations + ${legal} legal review`;

      const dot = document.getElementById("liveDot");
      const pill = document.getElementById("statusPill");
      dot.className = "live-dot";
      pill.className = "status-pill";

      if (untriaged.length > 0 && routinePrs.length > 0) {
        dot.classList.add("investigating");
        pill.classList.add("investigating");
        pill.textContent = `AGENT INVESTIGATING… (${routinePrs.length} PR ACTIVE)`;
      } else if (untriaged.length > 0) {
        dot.classList.add("alert");
        pill.classList.add("alert");
        pill.textContent = `${untriaged.length} UNTRIAGED INCIDENT — AGENT DISPATCHED`;
      } else if (routinePrs.length > 0) {
        dot.classList.add("investigating");
        pill.classList.add("investigating");
        pill.textContent = `AGENT INVESTIGATING… (PR #${routinePrs[0].number})`;
      } else {
        pill.textContent = "ALL SYSTEMS MONITORED · 0 UNTRIAGED";
      }
    }

    function renderIncidents() {
      const list = document.getElementById("incidentList");
      const sorted = [...state.incidents].sort((a, b) => {
        const sa = SEV_ORDER[effectiveSeverity(a)] ?? 9;
        const sb = SEV_ORDER[effectiveSeverity(b)] ?? 9;
        if (sa !== sb) return sa - sb;
        return (b.opened_at || "").localeCompare(a.opened_at || "");
      });

      list.innerHTML = sorted.map(inc => {
        const sev = effectiveSeverity(inc);
        const comment = getAgentComment(inc);
        const body = comment ? comment.body : "";
        const rootCause = extractField(body, "Root cause") || (sev === "NONE" ? "Feature request — routed to backlog (not an incident)." : "");
        const mitigation = extractField(body, "Immediate mitigation");
        const confidence = extractConfidence(body);
        const confClass = confidence === "HIGH" ? "conf-high" : (confidence ? "conf-med" : "");

        let timerHtml = "";
        if (sev === "UNTRIAGED") {
          const startMs = state.untriagedSeenAt[inc.id] || Date.parse(inc.opened_at) || Date.now();
          const elapsed = (Date.now() - startMs) / 1000;
          timerHtml = `
            <div class="timer-big" data-live-timer="${escapeHtml(inc.id)}">${formatElapsed(elapsed)}</div>
            <div class="timer-label">Live triage timer</div>
          `;
        } else if (state.triagedDuration[inc.id] !== undefined) {
          timerHtml = `
            <div class="timer-big frozen">${state.triagedDuration[inc.id]}s</div>
            <div class="timer-label">Triaged live</div>
          `;
        } else {
          timerHtml = `
            <div class="timer-big frozen">TRIAGED</div>
            <div class="timer-label">${escapeHtml((comment && comment.created_at || "").slice(0, 16).replace("T", " "))}</div>
          `;
        }

        const flipped = state.justTriaged.has(inc.id) ? " just-triaged" : "";

        return `
          <article class="incident-card sev-${sev}${flipped}">
            <div class="sev-col">
              <div class="sev-badge ${sev}">${sev === "NONE" ? "BACKLOG" : sev}</div>
              <div class="inc-id">${escapeHtml(inc.id)}</div>
            </div>

            <div>
              <div class="inc-title">${escapeHtml(inc.title)}</div>
              ${rootCause ? `<div class="inc-summary"><strong>Root cause:</strong> ${escapeHtml(rootCause)}</div>` : `<div class="inc-summary">${escapeHtml((inc.body || "").slice(0, 220))}…</div>`}
              ${mitigation ? `<div class="inc-mitigation">▸ ${escapeHtml(mitigation)}</div>` : ""}
              <div class="chip-row">
                ${confidence ? `<span class="chip ${confClass}">CONFIDENCE: ${escapeHtml(confidence)}</span>` : ""}
                ${inc.assignee ? `<span class="chip owner">OWNER: ${escapeHtml(inc.assignee.split("@")[0])}</span>` : ""}
                ${(inc.labels || []).map(l => `<span class="chip">${escapeHtml(l)}</span>`).join("")}
              </div>
              ${body ? `
                <details class="full-triage">
                  <summary>View full ops-agent triage comment &amp; guardrails</summary>
                  <pre>${escapeHtml(body)}</pre>
                </details>
              ` : ""}
            </div>

            <div class="timer-col">${timerHtml}</div>
          </article>
        `;
      }).join("");
    }

    function renderCompliance() {
      const table = document.getElementById("complianceTable");
      const meta = document.getElementById("complianceMeta");
      const comp = state.compliance;
      meta.textContent = comp.report_name ? `Source: reports/${comp.report_name}` : "No compliance report found";

      if (!comp.vendors || comp.vendors.length === 0) {
        table.innerHTML = "<tr><td>No compliance matrix available.</td></tr>";
        return;
      }

      const header = `
        <thead>
          <tr>
            <th>Policy Rule</th>
            ${comp.vendors.map(v => `<th>${escapeHtml(v)}</th>`).join("")}
          </tr>
        </thead>
      `;
      const rows = (comp.rows || []).map(r => `
        <tr>
          <td class="rule-cell">${escapeHtml(r.rule)}</td>
          ${comp.vendors.map(v => {
            const cell = (r.verdicts && r.verdicts[v]) || { status: "unknown", label: "—" };
            const text = cell.status === "compliant" ? "✅ COMPLIANT"
              : cell.status === "violation" ? "❌ VIOLATION"
              : cell.status === "watch" ? "⚠️ " + cell.label.replace("⚠️", "").trim()
              : cell.status === "legal" ? "⚖️ LEGAL REVIEW"
              : cell.label;
            return `<td><span class="cell-pill ${cell.status}">${escapeHtml(text)}</span></td>`;
          }).join("")}
        </tr>
      `).join("");

      table.innerHTML = header + "<tbody>" + rows + "</tbody>";

      const grid = document.getElementById("ghIssuesGrid");
      const relevant = state.ghIssues.filter(i =>
        !i.pull_request && (i.labels || []).some(l => ["compliance", "incident", "deadline"].includes(l.name))
      );
      if (relevant.length === 0) {
        grid.innerHTML = `<div class="meta-hint">Waiting for live GitHub Issues from ${escapeHtml(REPO)}…</div>`;
      } else {
        document.getElementById("ghIssuesMeta").textContent = `${relevant.length} open findings on GitHub`;
        grid.innerHTML = relevant.map(i => `
          <a class="gh-issue" href="${escapeHtml(i.html_url)}" target="_blank" rel="noopener">
            <div class="num">#${i.number} · opened ${escapeHtml((i.created_at || "").slice(0, 10))}</div>
            <div class="title">${escapeHtml(i.title)}</div>
            <div class="chip-row">
              ${(i.labels || []).map(l => `<span class="chip">${escapeHtml(l.name)}</span>`).join("")}
            </div>
          </a>
        `).join("");
      }
    }

    function renderAll() {
      renderDeadlineBanner();
      renderStatusAndKpis();
      renderIncidents();
      renderCompliance();
    }

    async function pollGitHub() {
      try {
        const headers = { Accept: "application/vnd.github+json" };
        const [dirRes, prsRes, issuesRes] = await Promise.all([
          fetch(`https://api.github.com/repos/${REPO}/contents/issues`, { headers }),
          fetch(`https://api.github.com/repos/${REPO}/pulls?state=open&per_page=10`, { headers }),
          fetch(`https://api.github.com/repos/${REPO}/issues?state=open&per_page=50`, { headers }),
        ]);

        if (prsRes.ok) state.openPrs = await prsRes.json();
        if (issuesRes.ok) state.ghIssues = await issuesRes.json();

        if (dirRes.ok) {
          const files = (await dirRes.json()).filter(f => f.name.endsWith(".json") && f.download_url);
          const fetched = await Promise.all(
            files.map(f => fetch(f.download_url + "?t=" + Date.now()).then(r => r.ok ? r.json() : null).catch(() => null))
          );
          const valid = fetched.filter(Boolean);
          if (valid.length > 0) {
            state.justTriaged.clear();
            valid.forEach(inc => {
              const untriagedNow = isUntriaged(inc);
              if (untriagedNow && !state.knownUntriaged.has(inc.id)) {
                state.knownUntriaged.add(inc.id);
                state.untriagedSeenAt[inc.id] = Date.now();
              } else if (!untriagedNow && state.knownUntriaged.has(inc.id)) {
                state.knownUntriaged.delete(inc.id);
                const started = state.untriagedSeenAt[inc.id] || Date.now();
                state.triagedDuration[inc.id] = Math.max(1, Math.round((Date.now() - started) / 1000));
                state.justTriaged.add(inc.id);
              }
            });
            state.incidents = valid;
          }
        }

        // Optional live deadlines.json (#21 producer schema: contracts[])
        const dlRes = await fetch(`https://raw.githubusercontent.com/${REPO}/main/reports/deadlines.json?t=${Date.now()}`);
        if (dlRes.ok) {
          const dl = await dlRes.json();
          const parsed = normalizeDeadlinesPayload(dl);
          if (parsed && parsed.length > 0) {
            state.deadlines = parsed;
            state.deadlinesSource = "reports/deadlines.json";
          }
        }

        state.lastPoll = new Date();
        state.pollError = null;
        document.getElementById("pollMeta").textContent =
          `Live synced at ${state.lastPoll.toLocaleTimeString()} · ${state.incidents.length} tickets · polling every 5s`;
      } catch (err) {
        state.pollError = err.message;
        document.getElementById("pollMeta").textContent =
          `Offline/rate-limited snapshot (${SNAPSHOT.built_at}) · retrying in 5s`;
      }
      renderAll();
    }

    function switchTab(tab) {
      const incView = document.getElementById("viewIncidents");
      const compView = document.getElementById("viewCompliance");
      document.getElementById("tabIncidents").classList.toggle("active", tab === "incidents");
      document.getElementById("tabCompliance").classList.toggle("active", tab === "compliance");
      incView.classList.toggle("hidden", tab !== "incidents");
      compView.classList.toggle("hidden", tab !== "compliance");
    }

    function toggleFullscreen() {
      if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
      else document.exitFullscreen?.();
    }

    function pollNow() { pollGitHub(); }

    // Keyboard shortcuts for stage presentation
    document.addEventListener("keydown", e => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
      if (e.key === "1") switchTab("incidents");
      if (e.key === "2") switchTab("compliance");
      if (e.key === "f" || e.key === "F") toggleFullscreen();
      if (e.key === "r" || e.key === "R") pollNow();
    });

    // Tick live timers every second
    setInterval(() => {
      document.querySelectorAll("[data-live-timer]").forEach(el => {
        const id = el.getAttribute("data-live-timer");
        const start = state.untriagedSeenAt[id] || Date.now();
        el.textContent = formatElapsed((Date.now() - start) / 1000);
      });
    }, 1000);

    // Initial render + live 5s polling
    state.incidents.forEach(inc => {
      if (isUntriaged(inc)) {
        state.knownUntriaged.add(inc.id);
        state.untriagedSeenAt[inc.id] = Date.parse(inc.opened_at) || Date.now();
      }
    });
    renderAll();
    pollGitHub();
    setInterval(pollGitHub, POLL_INTERVAL_MS);
  </script>
</body>
</html>
"""


def main() -> int:
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    snapshot = build_snapshot()
    # Prevent closing script tags inside JSON
    safe_json = json.dumps(snapshot, ensure_ascii=False).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__SNAPSHOT_JSON__", safe_json)
    out = SITE_DIR / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)} ({len(html):,} bytes, {len(snapshot['incidents'])} incidents)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
