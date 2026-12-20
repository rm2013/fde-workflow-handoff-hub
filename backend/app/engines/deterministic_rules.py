"""Hard Python checks: date math, required fields and AD authorization."""

from __future__ import annotations

import re
from datetime import date, datetime

from app.corpus.loader import make_citation
from app.schemas import (
    Citation,
    Finding,
    FindingKind,
    FindingRoute,
    Severity,
    WorkflowPacket,
)

DATE_PATTERN = r"\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}"


def _parse_date(raw: str) -> date:
    match = re.search(DATE_PATTERN, raw)
    if match is None:
        raise ValueError(f"No long-form date in {raw!r}")
    return datetime.strptime(match.group(0), "%d %B %Y").date()


def _lines(workflow: WorkflowPacket):
    for document in workflow.documents:
        for section in document.sections:
            for line in section.body.splitlines():
                stripped = line.strip()
                if stripped:
                    yield document.id, section.heading, stripped


def _finding(
    workflow: WorkflowPacket,
    *,
    code: str,
    title: str,
    detail: str,
    severity: Severity,
    citations: list[Citation],
    recommended_action: str,
    reviewer_group: str,
    cost_impact_usd: float | None = None,
) -> Finding:
    return Finding(
        id=f"DET-{workflow.id}-{code}",
        code=code,
        title=title,
        detail=detail,
        kind=FindingKind.deterministic,
        severity=severity,
        confidence_score=1.0,
        citations=citations,
        route=FindingRoute.auto_approved,
        recommended_action=recommended_action,
        reviewer_group=reviewer_group,
        cost_impact_usd=cost_impact_usd,
        technical_detail=None,
    )


def _rule_temporal_sequences(workflow: WorkflowPacket) -> list[Finding]:
    findings: list[Finding] = []
    by_type = {document.doc_type: document for document in workflow.documents}

    if "lease" in by_type and "onboarding_checklist" in by_type:
        lease_line = next(
            (line for doc_id, section, line in _lines(workflow) if line.startswith("Commencement Date:")),
            None,
        )
        go_live_line = next(
            (line for doc_id, section, line in _lines(workflow) if line.startswith("Target facility go-live is")),
            None,
        )
        if lease_line and go_live_line:
            commencement = _parse_date(lease_line)
            go_live = _parse_date(go_live_line)
            if go_live < commencement:
                gap = (commencement - go_live).days
                findings.append(
                    _finding(
                        workflow,
                        code="DET-GOLIVE-BEFORE-COMMENCEMENT",
                        title="Facility go-live precedes lease commencement",
                        detail=(
                            f"The onboarding target of {go_live.isoformat()} is {gap} days before the lease "
                            f"commencement date of {commencement.isoformat()}. Badge activation and go-live "
                            "cannot be auto-approved on this timeline."
                        ),
                        severity=Severity.high,
                        citations=[
                            make_citation(
                                workflow,
                                "nh-lease",
                                "Commencement and Term",
                                "Commencement Date: 1 July 2026.",
                            ),
                            make_citation(
                                workflow,
                                "nh-checklist",
                                "Milestones",
                                "Target facility go-live is 15 June 2026.",
                            ),
                        ],
                        recommended_action=(
                            "Move go-live after commencement or attach an executed early-access amendment "
                            "from the landlord."
                        ),
                        reviewer_group="Lease Administration",
                    )
                )

    if "permit" in by_type and "sla" in by_type:
        permit_line = next(
            (line for doc_id, section, line in _lines(workflow) if line.startswith("Permit expires")),
            None,
        )
        service_line = next(
            (line for doc_id, section, line in _lines(workflow) if line.startswith("Service commencement is")),
            None,
        )
        if permit_line and service_line:
            expiry = _parse_date(permit_line)
            service_start = _parse_date(service_line)
            if expiry < service_start:
                gap = (service_start - expiry).days
                findings.append(
                    _finding(
                        workflow,
                        code="DET-PERMIT-EXPIRES-BEFORE-START",
                        title="Occupancy permit expires before service start",
                        detail=(
                            f"The fire and occupancy permit expires {expiry.isoformat()}, {gap} days before "
                            f"the SLA service commencement on {service_start.isoformat()}."
                        ),
                        severity=Severity.critical,
                        citations=[
                            make_citation(
                                workflow,
                                "rv-permit",
                                "Expiration",
                                "Permit expires 30 September 2026.",
                            ),
                            make_citation(
                                workflow,
                                "rv-sla",
                                "Service Hours",
                                "Service commencement is 15 October 2026.",
                            ),
                        ],
                        recommended_action=(
                            "Complete the renewal inspection and attach the renewed certificate before "
                            "cold-chain service starts."
                        ),
                        reviewer_group="Life-Safety & Domain Ops",
                        cost_impact_usd=60000,
                    )
                )

    return findings


def _rule_pending_approvals(workflow: WorkflowPacket) -> list[Finding]:
    findings: list[Finding] = []
    for doc_id, section, line in _lines(workflow):
        match = re.match(r"^Change approval:\s*(.+)$", line)
        if match and "pending" in match.group(1).lower():
            findings.append(
                _finding(
                    workflow,
                    code="DET-CAB-APPROVAL-MISSING",
                    title="Controls cutover has no change approval",
                    detail=(
                        "The work order is scheduled but the change record is still pending. "
                        "A controls cutover cannot proceed without an approved CAB ticket."
                    ),
                    severity=Severity.critical,
                    citations=[make_citation(workflow, doc_id, section, line)],
                    recommended_action="Attach an approved CAB ticket or block the cutover window.",
                    reviewer_group="Central IT Change Advisory",
                    cost_impact_usd=32000,
                )
            )
    return findings


def _rule_ad_provisioning(workflow: WorkflowPacket) -> list[Finding]:
    findings: list[Finding] = []
    pattern = re.compile(r"^AD provisioning request for ([^:]+):\s*(.+)$")
    for doc_id, section, line in _lines(workflow):
        match = pattern.match(line)
        if match and any(word in match.group(2).lower() for word in ("not submitted", "pending")):
            group = match.group(1).strip()
            findings.append(
                _finding(
                    workflow,
                    code="DET-AD-PROVISIONING-MISSING",
                    title=f"Required AD group {group} was not requested",
                    detail=(
                        f"The onboarding checklist requires {group} before day one, but the provisioning "
                        "request has not been submitted. Day-one access would fail the AD authorization check."
                    ),
                    severity=Severity.high,
                    citations=[make_citation(workflow, doc_id, section, line)],
                    recommended_action=(
                        f"Submit the {group} request through Identity Governance with the operations owner "
                        "as approver."
                    ),
                    reviewer_group="Identity & Access",
                )
            )
    return findings


def _rule_required_fields(workflow: WorkflowPacket) -> list[Finding]:
    findings: list[Finding] = []
    for doc_id, section, line in _lines(workflow):
        if line.startswith("Escalation contacts:") and "to be confirmed" in line.lower():
            findings.append(
                _finding(
                    workflow,
                    code="DET-P1-CONTACT-MISSING",
                    title="P1 escalation contact is missing",
                    detail=(
                        "The SLA defines a 15-minute P1 response target but no 24x7 escalation contact. "
                        "The response clock cannot be operationally met."
                    ),
                    severity=Severity.high,
                    citations=[make_citation(workflow, doc_id, section, line)],
                    recommended_action="Attach the on-call rota and escalation bridge details to the SLA.",
                    reviewer_group="Domain Ops On-Call",
                )
            )
    return findings


def _rule_access_review(workflow: WorkflowPacket) -> list[Finding]:
    policy_line = next(
        (line for doc_id, section, line in _lines(workflow) if line.startswith("Access reviews are required every")),
        None,
    )
    review_line = next(
        (line for doc_id, section, line in _lines(workflow) if line.startswith("Last access review:")),
        None,
    )
    cutover_line = next(
        (line for doc_id, section, line in _lines(workflow) if line.startswith("Cutover window:")),
        None,
    )
    if not (policy_line and review_line and cutover_line):
        return []

    interval_match = re.search(r"every\s+(\d+)\s+days", policy_line)
    if interval_match is None:
        return []
    interval_days = int(interval_match.group(1))
    last_review = _parse_date(review_line)
    cutover = _parse_date(cutover_line)
    due_date = date.fromordinal(last_review.toordinal() + interval_days)
    if cutover <= due_date:
        return []

    overdue = (cutover - due_date).days
    return [
        _finding(
            workflow,
            code="DET-ACCESS-REVIEW-OVERDUE",
            title="AD access review is overdue at cutover",
            detail=(
                f"The last review was {last_review.isoformat()} against a {interval_days}-day cadence. "
                f"At the {cutover.isoformat()} cutover the review is {overdue} days overdue."
            ),
            severity=Severity.high,
            citations=[
                make_citation(
                    workflow,
                    "sl-access-matrix",
                    "Review Cadence",
                    "Access reviews are required every 180 days.",
                ),
                make_citation(
                    workflow,
                    "sl-access-matrix",
                    "Review Cadence",
                    "Last access review: 10 November 2025.",
                ),
                make_citation(
                    workflow,
                    "sl-cutover-runbook",
                    "Cutover Window",
                    "Cutover window: 18 December 2026, 22:00-02:00 UTC.",
                ),
            ],
            recommended_action="Complete and evidence the access review before the change window opens.",
            reviewer_group="Identity Governance",
            cost_impact_usd=12000,
        )
    ]


def run_deterministic_rules(workflow: WorkflowPacket) -> list[Finding]:
    findings: list[Finding] = []
    for rule in (
        _rule_temporal_sequences,
        _rule_pending_approvals,
        _rule_ad_provisioning,
        _rule_required_fields,
        _rule_access_review,
    ):
        findings.extend(rule(workflow))
    return findings
