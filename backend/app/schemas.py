"""Pydantic v2 contracts shared by the API, engines and services."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CONFIDENCE_THRESHOLD = 0.80


class Role(str, Enum):
    domain_ops = "domain_ops"
    central_it = "central_it"
    executive = "executive"


class Severity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class FindingKind(str, Enum):
    deterministic = "deterministic"
    semantic = "semantic"


class FindingRoute(str, Enum):
    auto_approved = "auto_approved"
    hitl_queue = "hitl_queue"


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1)
    doc_name: str = Field(min_length=1)
    section: str = Field(min_length=1)
    exact_quote: str = Field(min_length=8)


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    code: str
    title: str
    detail: str
    kind: FindingKind
    severity: Severity
    confidence_score: float = Field(ge=0.0, le=1.0)
    citations: list[Citation] = Field(min_length=1)
    route: FindingRoute
    recommended_action: str
    reviewer_group: str
    cost_impact_usd: float | None = Field(default=None, ge=0.0)
    technical_detail: str | None = None
    redacted_fields: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_route_contract(self) -> "Finding":
        expected = (
            FindingRoute.auto_approved
            if self.confidence_score >= CONFIDENCE_THRESHOLD
            else FindingRoute.hitl_queue
        )
        if self.route != expected:
            raise ValueError(
                f"route {self.route.value!r} violates the confidence contract: "
                f"{self.confidence_score:.2f} requires {expected.value!r}"
            )
        return self


class DocumentSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heading: str
    body: str


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    doc_type: str
    source_channel: str
    classification: str
    allowed_roles: list[Role] = Field(min_length=1)
    sections: list[DocumentSection] = Field(min_length=1)
    token_count: int = Field(ge=0)
    received_at: datetime
    checksum: str


class WorkflowPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    anchor_domain: str
    site: str
    status: Literal["intake", "reconciling", "hitl_review", "ready_for_handoff"]
    priority: Literal["P0", "P1", "P2"]
    sla_due: str
    submitted_by: str
    intake_channels: list[str]
    owner_business: str
    owner_it: str
    tags: list[str]
    documents: list[Document] = Field(min_length=1)
    findings: list[Finding] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class WorkflowSummary(BaseModel):
    id: str
    name: str
    site: str
    status: Literal["intake", "reconciling", "hitl_review", "ready_for_handoff"]
    priority: Literal["P0", "P1", "P2"]
    sla_due: str
    docs_total: int
    docs_visible: int
    owner_business: str


class RolePolicy(BaseModel):
    role: Role
    label: str
    ad_group: str
    description: str
    capabilities: list[str]
    can_view_cost: bool
    can_view_technical: bool


class AccessCounts(BaseModel):
    visible: int
    total: int


class BootstrapResponse(BaseModel):
    anchor_domain: str
    generated_at: datetime
    mode: Literal["mock", "live"]
    subq_configured: bool
    role: Role
    role_policy: RolePolicy
    workflows: list[WorkflowSummary]


class TraceStep(BaseModel):
    step: int
    tool: str
    label: str
    status: Literal["ok", "warning", "routed"]
    detail: str
    duration_ms: int


class AuditSummary(BaseModel):
    documents_total: int
    documents_visible: int
    findings_total: int
    findings_visible: int
    auto_approved: int
    hitl_queue: int
    critical_findings: int
    average_confidence: float
    confidence_threshold: float


class AuditRequest(BaseModel):
    workflow_id: str
    role: Role = Role.domain_ops


class AuditResponse(BaseModel):
    run_id: str
    generated_at: datetime
    mode: Literal["mock", "live"]
    role: Role
    role_policy: RolePolicy
    workflow: WorkflowPacket
    trace: list[TraceStep]
    summary: AuditSummary
    document_access: AccessCounts
    finding_access: AccessCounts
    redactions: list[str]


class EvalRequest(BaseModel):
    workflow_id: str


class EvalResult(BaseModel):
    engine: Literal["subq_full_context", "chunked_rag"]
    recall: float = Field(ge=0.0, le=1.0)
    grounding: float = Field(ge=0.0, le=1.0)
    latency_ms: int = Field(ge=0)
    cost_usd: float = Field(ge=0.0)
    input_tokens: int = Field(ge=0)
    cached_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cache_hit_rate: float = Field(ge=0.0, le=1.0)
    cases_passed: int = Field(ge=0)
    cases_total: int = Field(ge=1)
    notes: str


class EvalDeltas(BaseModel):
    """Full-context engine minus the chunked RAG baseline."""

    recall: float
    grounding: float
    latency_ms: int
    cost_usd: float


class ContextEconomics(BaseModel):
    corpus_tokens: int
    cached_tokens: int
    cache_hit_rate: float
    uncached_tokens: int
    input_price_per_million: float
    cached_input_price_per_million: float
    output_price_per_million: float
    full_context_cost_usd: float
    rag_cost_usd: float
    cache_savings_usd: float
    projected_monthly_runs: int
    projected_monthly_savings_usd: float


class EvalComparison(BaseModel):
    workflow_id: str
    workflow_name: str
    generated_at: datetime
    mode: Literal["mock", "live"]
    golden_cases: int
    results: list[EvalResult]
    deltas: EvalDeltas
    context_economics: ContextEconomics
    summary: str


class HandoffGate(BaseModel):
    id: str
    name: str
    category: Literal["Eval", "Observability", "Security", "Owner Sign-off"]
    status: Literal["passed", "in_progress", "blocked"]
    owner: Literal["FDE", "Central IT", "Business Owner"]
    evidence: str
    acceptance_criteria: str
    blocking: bool


class HandoffCriteria(BaseModel):
    business_owner: list[str]
    central_it: list[str]
    fde: list[str]


class OwnershipModel(BaseModel):
    business_owner: str
    platform_owner: str
    fde_owner: str
    support_model: str
    escalation_path: list[str]
    handoff_criteria: HandoffCriteria


class HandoffBlueprint(BaseModel):
    workflow_id: str
    workflow_name: str
    generated_at: datetime
    role: Role
    readiness_score: float = Field(ge=0.0, le=1.0)
    status: Literal["ready", "conditional", "blocked"]
    gates: list[HandoffGate]
    ownership: OwnershipModel
    runbook: list[str]
    open_risks: list[str]
    next_actions: list[str]
    eval_evidence: str | None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    mode: Literal["mock", "live"]
    subq_configured: bool
    subq_model: str
    workflows: int
    documents: int
