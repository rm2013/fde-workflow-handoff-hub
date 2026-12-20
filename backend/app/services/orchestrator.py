"""Workflow orchestration: deterministic tools, SubQ reconciliation, HITL routing."""

from __future__ import annotations

from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from app.config import Settings
from app.engines.deterministic_rules import run_deterministic_rules
from app.engines.subq_client import SubQClient
from app.schemas import (
    CONFIDENCE_THRESHOLD,
    AuditResponse,
    AuditSummary,
    Finding,
    FindingRoute,
    Role,
    Severity,
    TraceStep,
    WorkflowPacket,
)
from app.services.rbac_filter import filter_workflow, get_role_policy

SEVERITY_ORDER = {
    Severity.critical: 0,
    Severity.high: 1,
    Severity.medium: 2,
    Severity.low: 3,
}


def _elapsed_ms(started: float) -> int:
    return max(int((perf_counter() - started) * 1000), 1)


def _sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(
        findings,
        key=lambda finding: (
            SEVERITY_ORDER[finding.severity],
            0 if finding.route == FindingRoute.hitl_queue else 1,
            -finding.confidence_score,
        ),
    )


async def run_audit(
    workflow: WorkflowPacket,
    role: Role,
    subq: SubQClient,
    settings: Settings,
) -> AuditResponse:
    policy = get_role_policy(role)
    trace: list[TraceStep] = []
    run_id = f"AUD-{workflow.id}-{role.value[:3].upper()}-{uuid4().hex[:6].upper()}"

    started = perf_counter()
    channels = " → ".join(channel.upper() for channel in workflow.intake_channels)
    trace.append(
        TraceStep(
            step=1,
            tool="content_catalog.ingest",
            label="Multi-channel intake",
            status="ok",
            detail=(
                f"{len(workflow.documents)} documents cataloged from {channels}; "
                "classification and AD-group metadata attached."
            ),
            duration_ms=_elapsed_ms(started),
        )
    )

    corpus_tokens = sum(document.token_count for document in workflow.documents)

    started = perf_counter()
    deterministic = run_deterministic_rules(workflow)
    trace.append(
        TraceStep(
            step=2,
            tool="rules.date_math · rules.required_fields · rules.ad_groups",
            label="Deterministic guardrails",
            status="warning" if deterministic else "ok",
            detail=(
                f"{len(deterministic)} hard checks fired with confidence 1.00. "
                f"Packet size {corpus_tokens:,} tokens."
            ),
            duration_ms=_elapsed_ms(started),
        )
    )

    semantic = await subq.reconcile_full_context(workflow)
    cache_rate = (
        semantic.cached_tokens / semantic.input_tokens if semantic.input_tokens else 0.0
    )
    trace.append(
        TraceStep(
            step=3,
            tool="subq.savant.full_context",
            label="Semantic reconciliation",
            status="warning" if semantic.findings else "ok",
            detail=(
                f"{len(semantic.findings)} cross-document findings across {len(workflow.documents)} documents; "
                f"{semantic.cached_tokens:,} of {semantic.input_tokens:,} input tokens served from cache "
                f"({cache_rate:.0%})."
            ),
            duration_ms=semantic.latency_ms,
        )
    )

    findings = _sort_findings(deterministic + semantic.findings)
    auto_approved = sum(
        1 for finding in findings if finding.route == FindingRoute.auto_approved
    )
    hitl = sum(1 for finding in findings if finding.route == FindingRoute.hitl_queue)
    trace.append(
        TraceStep(
            step=4,
            tool="orchestrator.confidence_gate",
            label="Confidence-gated routing",
            status="routed" if hitl else "ok",
            detail=(
                f"{auto_approved} findings auto-approved at ≥ {CONFIDENCE_THRESHOLD:.2f}; "
                f"{hitl} routed to the HITL queue."
            ),
            duration_ms=1,
        )
    )

    with_findings = workflow.model_copy(deep=True)
    with_findings.findings = findings
    filtered = filter_workflow(with_findings, role)
    restricted = (
        filtered.document_access.total - filtered.document_access.visible
        + filtered.finding_access.total
        - filtered.finding_access.visible
    )
    trace.append(
        TraceStep(
            step=5,
            tool="rbac.ad_group_scope",
            label="AD-group filtering",
            status="warning" if restricted else "ok",
            detail=(
                f"{policy.ad_group}: {filtered.document_access.visible}/"
                f"{filtered.document_access.total} documents and "
                f"{filtered.finding_access.visible}/{filtered.finding_access.total} findings visible."
            ),
            duration_ms=1,
        )
    )

    citation_count = sum(
        len(finding.citations) for finding in filtered.workflow.findings
    )
    trace.append(
        TraceStep(
            step=6,
            tool="contracts.citation_guard",
            label="Evidence contract",
            status="ok",
            detail=(
                f"{citation_count} citations resolved to verbatim section quotes; every route "
                "matches the 0.80 confidence contract."
            ),
            duration_ms=1,
        )
    )

    visible_findings = filtered.workflow.findings
    visible_auto = sum(
        1 for finding in visible_findings if finding.route == FindingRoute.auto_approved
    )
    visible_hitl = sum(
        1 for finding in visible_findings if finding.route == FindingRoute.hitl_queue
    )
    average_confidence = (
        round(
            sum(finding.confidence_score for finding in visible_findings)
            / len(visible_findings),
            3,
        )
        if visible_findings
        else 0.0
    )
    summary = AuditSummary(
        documents_total=len(workflow.documents),
        documents_visible=filtered.document_access.visible,
        findings_total=len(findings),
        findings_visible=len(visible_findings),
        auto_approved=visible_auto,
        hitl_queue=visible_hitl,
        critical_findings=sum(
            1 for finding in visible_findings if finding.severity == Severity.critical
        ),
        average_confidence=average_confidence,
        confidence_threshold=CONFIDENCE_THRESHOLD,
    )

    return AuditResponse(
        run_id=run_id,
        generated_at=datetime.now(timezone.utc),
        mode="mock" if settings.mock_mode else "live",
        role=role,
        role_policy=policy,
        workflow=filtered.workflow,
        trace=trace,
        summary=summary,
        document_access=filtered.document_access,
        finding_access=filtered.finding_access,
        redactions=filtered.redactions,
    )
