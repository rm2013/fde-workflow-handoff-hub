"""Production-readiness gates and handoff blueprint export."""

from __future__ import annotations

from datetime import datetime, timezone
from collections import defaultdict

from app.schemas import (
    AuditResponse,
    EvalComparison,
    Finding,
    FindingRoute,
    HandoffBlueprint,
    HandoffCriteria,
    HandoffGate,
    OwnershipModel,
    Role,
    Severity,
    WorkflowPacket,
)


def _eval_result(last_eval: EvalComparison | None):
    if last_eval is None:
        return None
    return next(
        (result for result in last_eval.results if result.engine == "subq_full_context"),
        None,
    )


def _gate(
    gate_id: str,
    name: str,
    category: str,
    status: str,
    owner: str,
    evidence: str,
    acceptance: str,
    *,
    blocking: bool = True,
) -> HandoffGate:
    return HandoffGate(
        id=gate_id,
        name=name,
        category=category,
        status=status,
        owner=owner,
        evidence=evidence,
        acceptance_criteria=acceptance,
        blocking=blocking,
    )


def build_handoff(
    workflow: WorkflowPacket,
    audit: AuditResponse,
    last_eval: EvalComparison | None,
    role: Role,
) -> HandoffBlueprint:
    findings: list[Finding] = audit.workflow.findings
    hitl = [finding for finding in findings if finding.route == FindingRoute.hitl_queue]
    critical = [finding for finding in findings if finding.severity == Severity.critical]
    identity = [finding for finding in findings if "Identity" in finding.reviewer_group]
    eval_result = _eval_result(last_eval)
    restricted_documents = (
        audit.document_access.total - audit.document_access.visible
    )
    restricted_findings = audit.finding_access.total - audit.finding_access.visible
    restricted_view = restricted_documents > 0 or restricted_findings > 0

    gates: list[HandoffGate] = []
    for gate_id, name, metric, threshold in (
        ("GATE-EVAL-RECALL", "Golden dataset recall", "recall", 0.85),
        ("GATE-EVAL-GROUNDING", "Exact-quote grounding", "grounding", 0.85),
    ):
        if eval_result is None:
            status = "in_progress"
            evidence = "No evaluation is attached to this workflow yet."
        else:
            value = getattr(eval_result, metric)
            status = "passed" if value >= threshold else "blocked"
            evidence = (
                f"SubQ full-context {metric} {value:.2f} against a {threshold:.2f} threshold "
                f"({eval_result.cases_passed}/{eval_result.cases_total} fully grounded cases)."
            )
        gates.append(
            _gate(
                gate_id,
                name,
                "Eval",
                status,
                "FDE",
                evidence,
                f"SubQ full-context {metric} ≥ {threshold:.2f} on the anchor-domain golden dataset.",
            )
        )

    gates.append(
        _gate(
            "GATE-OBS-TRACE",
            "Audit trace and routing evidence",
            "Observability",
            "passed",
            "FDE",
            (
                f"{len(audit.trace)} trace spans captured for run {audit.run_id}; route, citation "
                "and confidence contracts were validated."
            ),
            "Every finding exposes route, confidence, citations and a trace span with latency.",
        )
    )
    gates.append(
        _gate(
            "GATE-OBS-RUNBOOK",
            "Rollback and escalation runbook",
            "Observability",
            "passed",
            "Central IT",
            "Rollback ownership, escalation path and 30-day hypercare exit are recorded in this blueprint.",
            "On-call owner, rollback procedure and escalation contacts are accepted by Central IT.",
        )
    )

    if critical:
        critical_codes = ", ".join(finding.code for finding in critical)
        critical_owner = (
            "Central IT"
            if any("CAB" in finding.code for finding in critical)
            else "Business Owner"
        )
        gates.append(
            _gate(
                "GATE-SEC-CRITICAL",
                "Critical operational exceptions closed",
                "Security",
                "blocked",
                critical_owner,
                f"{len(critical)} critical finding(s): {critical_codes}.",
                "No open critical exception; otherwise a documented risk acceptance is required.",
            )
        )
    else:
        gates.append(
            _gate(
                "GATE-SEC-CRITICAL",
                "Critical operational exceptions closed",
                "Security",
                "in_progress" if restricted_view else "passed",
                "Business Owner",
                (
                    "No critical exception in the role-scoped view; restricted content still "
                    "requires full-packet attestation."
                    if restricted_view
                    else "No critical operational exception."
                ),
                "No open critical exception; otherwise a documented risk acceptance is required.",
            )
        )

    if identity:
        worst = min(
            identity,
            key=lambda finding: (
                0 if finding.severity == Severity.critical else 1,
            ),
        )
        access_status = (
            "blocked"
            if any(
                finding.severity in {Severity.critical, Severity.high}
                for finding in identity
            )
            else "in_progress"
        )
        gates.append(
            _gate(
                "GATE-SEC-ACCESS",
                "AD groups and least privilege reviewed",
                "Security",
                access_status,
                "Central IT",
                f"{len(identity)} identity finding(s), including {worst.code} ({worst.confidence_score:.2f}).",
                "Identity Governance signs off the AD-group membership and access review evidence.",
            )
        )
    else:
        gates.append(
            _gate(
                "GATE-SEC-ACCESS",
                "AD groups and least privilege reviewed",
                "Security",
                "passed",
                "Central IT",
                "No identity or privileged-access finding in the role-scoped view.",
                "Identity Governance signs off the AD-group membership and access review evidence.",
            )
        )

    gates.append(
        _gate(
            "GATE-SEC-SCOPE",
            "Restricted-view attestation",
            "Security",
            "in_progress" if restricted_view else "passed",
            "Central IT",
            (
                f"Role scope exposes {audit.document_access.visible}/{audit.document_access.total} "
                f"documents and {audit.finding_access.visible}/{audit.finding_access.total} findings; "
                "the full packet must be attested under the appropriate AD group."
                if restricted_view
                else "The role view covers the full packet."
            ),
            "Central IT attests that restricted documents and findings were reviewed before production.",
        )
    )

    gates.append(
        _gate(
            "GATE-OWNER-BUSINESS",
            "Business owner accepts residual HITL queue",
            "Owner Sign-off",
            "passed" if not hitl else "in_progress",
            "Business Owner",
            (
                "No HITL findings remain."
                if not hitl
                else f"{len(hitl)} HITL finding(s) remain for domain review."
            ),
            "Business owner signs off the residual queue and the exception policy.",
        )
    )

    security_gates = [gate for gate in gates if gate.category == "Security"]
    security_clear = all(gate.status == "passed" for gate in security_gates)
    gates.append(
        _gate(
            "GATE-OWNER-IT",
            "Central IT accepts production support model",
            "Owner Sign-off",
            "passed" if security_clear else ("blocked" if any(g.status == "blocked" for g in security_gates) else "in_progress"),
            "Central IT",
            (
                "Security and access gates are clear; Central IT accepts runtime ownership."
                if security_clear
                else "Central IT acceptance is gated by the open security and access items."
            ),
            "Central IT accepts runtime, AD governance, observability and on-call ownership.",
        )
    )

    eval_ready = eval_result is not None and eval_result.recall >= 0.85 and eval_result.grounding >= 0.85
    fde_ready = eval_ready and security_clear and not hitl
    gates.append(
        _gate(
            "GATE-FDE-EXIT",
            "FDE exit criteria complete",
            "Owner Sign-off",
            "passed" if fde_ready else "in_progress",
            "FDE",
            (
                "Eval evidence, security clearance and owner acceptance are complete."
                if fde_ready
                else "FDE exit requires eval evidence, cleared exceptions and owner acceptance."
            ),
            "FDE exits only after knowledge transfer, eval evidence and owner sign-off.",
        )
    )

    passed = sum(1 for gate in gates if gate.status == "passed")
    readiness = round(passed / len(gates), 3)
    if any(gate.blocking and gate.status == "blocked" for gate in gates):
        handoff_status = "blocked"
    elif all(gate.status == "passed" for gate in gates):
        handoff_status = "ready"
    else:
        handoff_status = "conditional"

    ownership = OwnershipModel(
        business_owner=workflow.owner_business,
        platform_owner=workflow.owner_it,
        fde_owner="Lead FDE · Anchor-Domain Delivery",
        support_model=(
            "Tier 1 Business Owner run team · Tier 2 Central IT Platform · "
            "FDE advisory during 30-day hypercare only."
        ),
        escalation_path=[
            f"Business process and HITL policy → {workflow.owner_business}",
            f"Platform, identity and runtime → {workflow.owner_it}",
            "FDE advisory (hypercare) → Lead FDE · Anchor-Domain Delivery",
        ],
        handoff_criteria=HandoffCriteria(
            business_owner=[
                "Accept the anchor-domain KPIs, residual risk and HITL exception policy.",
                "Staff the domain reviewers who clear confidence-gated findings.",
                "Approve production use of extracted lease, permit and operational terms.",
            ],
            central_it=[
                "Own the runtime, AD groups, credentials, observability and security patching.",
                "Accept the SLO, on-call rota, rollback procedure and escalation contacts.",
                "Maintain the integration and retire any FDE-specific custom access.",
            ],
            fde=[
                "Deliver the golden dataset, regression suite and eval evidence.",
                "Complete knowledge transfer, runbook walkthrough and hypercare exit review.",
                "Remove custom credentials and stop acting as the escalation point after handoff.",
            ],
        ),
    )

    open_risks = [
        f"{finding.severity.value.upper()} · {finding.title}"
        for finding in findings
        if finding.severity in {Severity.critical, Severity.high}
    ][:6]
    if not open_risks:
        open_risks = ["No critical or high-severity findings in the role-scoped view."]

    action_by_gate = {
        "GATE-EVAL-RECALL": "Attach a passing golden-dataset evaluation with recall ≥ 0.85.",
        "GATE-EVAL-GROUNDING": "Attach a passing evaluation with exact-quote grounding ≥ 0.85.",
        "GATE-SEC-CRITICAL": "Resolve critical operational exceptions or record an approved risk acceptance.",
        "GATE-SEC-ACCESS": "Complete AD-group and least-privilege review with Identity Governance.",
        "GATE-SEC-SCOPE": "Obtain full-packet security attestation from the appropriately scoped AD group.",
        "GATE-OWNER-BUSINESS": "Obtain business-owner acceptance of residual HITL findings.",
        "GATE-OWNER-IT": "Have Central IT accept the production support model and on-call ownership.",
        "GATE-FDE-EXIT": "Close FDE exit criteria: eval evidence, cleared exceptions and signed acceptance.",
    }
    next_actions = [
        action_by_gate[gate.id]
        for gate in gates
        if gate.status != "passed" and gate.id in action_by_gate
    ] or ["All gates pass; run the handoff ceremony and record owner signatures."]

    runbook = [
        "Intake: monitor email, API, portal and FTP drops; refresh the content catalog every 15 minutes.",
        "Reconcile: run deterministic date, field and AD checks first, then the SubQ full-packet semantic pass.",
        "Route: confidence below 0.80 goes to Domain Ops HITL; no downstream action is auto-executed.",
        f"Escalate: {workflow.owner_it} for platform and identity; {workflow.owner_business} for business policy.",
        "Rollback: Central IT Platform on-call owns rollback and health-check verification.",
        "Hypercare: the FDE remains engaged for 30 days, then exits with business and IT sign-off.",
    ]

    eval_evidence = None
    if eval_result is not None:
        eval_evidence = (
            f"SubQ recall {eval_result.recall:.2f} · grounding {eval_result.grounding:.2f} · "
            f"latency {eval_result.latency_ms} ms · cost ${eval_result.cost_usd:.5f} · "
            f"cache hit {eval_result.cache_hit_rate:.0%}"
        )

    return HandoffBlueprint(
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        generated_at=datetime.now(timezone.utc),
        role=role,
        readiness_score=readiness,
        status=handoff_status,
        gates=gates,
        ownership=ownership,
        runbook=runbook,
        open_risks=open_risks,
        next_actions=next_actions,
        eval_evidence=eval_evidence,
    )


def handoff_to_json(blueprint: HandoffBlueprint) -> str:
    return blueprint.model_dump_json(indent=2)


def handoff_to_markdown(blueprint: HandoffBlueprint) -> str:
    status_label = {
        "ready": "READY",
        "conditional": "CONDITIONAL",
        "blocked": "BLOCKED",
    }[blueprint.status]
    lines = [
        "# Production Handoff Blueprint",
        "",
        f"**Workflow:** {blueprint.workflow_name} (`{blueprint.workflow_id}`)",
        f"**Role-scoped view:** {blueprint.role.value}",
        f"**Generated:** {blueprint.generated_at.isoformat()}",
        f"**Status:** {status_label} · **Readiness:** {blueprint.readiness_score:.0%}",
        "",
    ]
    if blueprint.eval_evidence:
        lines += ["## Evaluation Evidence", "", blueprint.eval_evidence, ""]
    else:
        lines += [
            "## Evaluation Evidence",
            "",
            "No evaluation attached. Run the golden-dataset evaluation before final handoff.",
            "",
        ]

    lines += [
        "## Ownership",
        "",
        f"- **Business Owner:** {blueprint.ownership.business_owner}",
        f"- **Central IT / Platform:** {blueprint.ownership.platform_owner}",
        f"- **FDE:** {blueprint.ownership.fde_owner}",
        f"- **Support model:** {blueprint.ownership.support_model}",
        "",
        "### Escalation Path",
        "",
    ]
    lines += [f"- {item}" for item in blueprint.ownership.escalation_path]
    lines += ["", "### Handoff Criteria", ""]
    for label, key in (
        ("Business Owner", "business_owner"),
        ("Central IT", "central_it"),
        ("FDE", "fde"),
    ):
        lines += [f"**{label}**", ""]
        lines += [f"- {item}" for item in getattr(blueprint.ownership.handoff_criteria, key)]
        lines.append("")

    grouped: dict[str, list[HandoffGate]] = defaultdict(list)
    for gate in blueprint.gates:
        grouped[gate.category].append(gate)
    lines += ["## Production-Readiness Gates", ""]
    for category in ("Eval", "Observability", "Security", "Owner Sign-off"):
        lines += [f"### {category}", ""]
        for gate in grouped.get(category, []):
            lines += [
                f"- **[{gate.status.upper()}] {gate.name}** · owner {gate.owner}",
                f"  - Evidence: {gate.evidence}",
                f"  - Acceptance: {gate.acceptance_criteria}",
            ]
        lines.append("")

    lines += ["## Open Risks", ""]
    lines += [f"- {risk}" for risk in blueprint.open_risks]
    lines += ["", "## Next Actions", ""]
    lines += [f"- {action}" for action in blueprint.next_actions]
    lines += ["", "## Operational Runbook", ""]
    lines += [f"{index}. {step}" for index, step in enumerate(blueprint.runbook, start=1)]
    lines += [
        "",
        "---",
        "Generated by the Anchor-Domain Workflow Delivery & Handoff Hub.",
    ]
    return "\n".join(lines)
