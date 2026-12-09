"""The output contract: `ops/latest.json` (schema_version 1.0).

Every report the agent writes is validated against these models before it touches disk,
whichever mode produced it. Additive over the reference report:

  run.changes   what moved since the previous run (the always-on part):
                {"since_run": str | null, "new": [ref], "changed": [ref], "removed": [ref]}
                where a ref is "issues/PROD-4521.json", "contracts/acme-data-platform.md"
                or "deploys/recent.json#payment-service@v4.8.2".
  trace         step-by-step reasoning record for the dashboard (see Trace).
  run.degraded  LLM stages that fell back to heuristics in this run, e.g. ["triage"].
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["P0", "P1", "P2", "P3"]
RuleName = Literal[
    "data_residency", "audit_rights", "termination", "liability_cap",
    "subprocessors", "breach_notification", "governing_law",
]
RULES: tuple[str, ...] = RuleName.__args__


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(Model):
    source: str = Field(description="Repo path, optionally with #anchor, e.g. deploys/recent.json#svc@v1")
    quote: str = Field(description="Verbatim text from the source; ' ... ' may join verbatim fragments")


class RuledOut(Model):
    hypothesis: str
    why: str


class Action(Model):
    type: Literal["investigate", "mitigate", "fix", "communicate", "triage"]
    action: str
    owner: str
    risk: Literal["none", "low", "medium", "high"]
    requires_human: bool


class DeployRef(Model):
    service: str
    version: str
    commit: str
    deployed_at: str
    last_known_good: str
    rollback_available: bool


class SuspectedCause(Model):
    deploy: DeployRef | None
    delta_minutes: int | None = Field(description="Minutes from deploy to symptom onset; null if not causal-ordered")
    summary: str


class Runbook(Model):
    path: str
    section: str


class Incident(Model):
    id: str
    title: str
    opened_at: str
    classification: Literal["incident", "not_incident"]
    severity: Severity | None
    confidence: float = Field(ge=0, le=1)
    cluster: str
    linked_to: list[str]
    assignee_suggestion: str
    suspected_cause: SuspectedCause | None
    runbook: Runbook | None
    recommended_actions: list[Action]
    do_not: list[str]
    evidence: list[Evidence] = Field(min_length=1)
    ruled_out: list[RuledOut]


class TimelineEvent(Model):
    at: str
    kind: Literal["issue", "deploy", "signal"]
    ref: str
    label: str


class Finding(Model):
    rule: RuleName
    status: Literal["ok", "warning", "violation"]
    clause: str
    quote: str
    reasoning: str
    remediation: str | None


class ContractReview(Model):
    contract: str
    vendor: str
    status: Literal["compliant", "warnings", "violations"]
    findings: list[Finding]


class ActionLog(Model):
    at: str
    kind: str
    target: str
    status: Literal["proposed", "executed", "needs_human", "failed", "skipped"]
    detail: str


class Changes(Model):
    since_run: str | None
    new: list[str]
    changed: list[str]
    removed: list[str]


class Run(Model):
    id: str
    as_of: str
    generated_at: str
    mode: Literal["llm", "heuristic", "reference"]
    models: dict[str, str]
    duration_s: float
    tool_calls: int
    sources_read: list[str]
    changes: Changes | None = None
    degraded: list[str] = []
    schedule: str | None = None
    next_run_at: str | None = None


class Deadline(Model):
    at: str
    label: str


class Summary(Model):
    headline: str
    counts: dict[str, int]
    incidents_open: int
    root_causes: int
    compliance: dict[str, int]
    deadline: Deadline | None


class TraceStep(Model):
    n: int
    kind: Literal["tool", "thought", "model_call", "guardrail", "submit"]
    title: str
    tool: str | None = None
    input: dict = {}
    output_summary: str | None = None
    issue_ids: list[str] = []
    contract: str | None = None
    status: Literal["ok", "rejected"] | None = None
    text: str | None = None
    t_ms: int | None = None


class Trace(Model):
    """How the run reached its conclusions. source: live (recorded during an LLM run), replayed
    (tool calls re-executed from a run's log after the fact; no model thoughts), heuristic."""
    source: Literal["live", "replayed", "heuristic"]
    steps: list[TraceStep]


class Report(Model):
    schema_version: Literal["1.0"]
    run: Run
    summary: Summary
    incidents: list[Incident]
    timeline: list[TimelineEvent]
    compliance: list[ContractReview]
    actions_log: list[ActionLog]
    trace: Trace | None = None
