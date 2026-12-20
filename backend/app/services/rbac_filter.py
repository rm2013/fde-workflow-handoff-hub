"""AD-group-style role scoping for documents, findings and sensitive fields."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas import AccessCounts, Role, RolePolicy, WorkflowPacket

ROLE_POLICIES: dict[Role, RolePolicy] = {
    Role.domain_ops: RolePolicy(
        role=Role.domain_ops,
        label="Domain Ops",
        ad_group="GRP-FDE-Anchor-DomainOps",
        description=(
            "Lease, facilities, permitting and HITL review for the anchor domain. "
            "Commercial and platform-internal fields remain restricted."
        ),
        capabilities=[
            "Read operational documents and exact-quote citations",
            "Resolve HITL exceptions and assign domain reviewers",
            "View confidence, routing and SLA evidence",
            "No platform-internal detail or cost exposure fields",
        ],
        can_view_cost=False,
        can_view_technical=False,
    ),
    Role.central_it: RolePolicy(
        role=Role.central_it,
        label="Central IT / Platform",
        ad_group="GRP-FDE-CentralIT-Platform",
        description=(
            "Platform engineering, identity governance and production support. "
            "Technical internals are visible; commercial cost fields are not."
        ),
        capabilities=[
            "Read platform, network, identity and cutover documents",
            "View technical detail on findings",
            "Approve AD-group and observability gates",
            "No commercial cost exposure fields",
        ],
        can_view_cost=False,
        can_view_technical=True,
    ),
    Role.executive: RolePolicy(
        role=Role.executive,
        label="Executive Sponsor",
        ad_group="GRP-FDE-Executive-Sponsor",
        description=(
            "Portfolio oversight and owner sign-off. Cost exposure is visible; "
            "deep platform internals are summarized rather than exposed."
        ),
        capabilities=[
            "Read commercial, permit and governance summaries",
            "View cost exposure on findings",
            "Approve business-owner acceptance and readiness",
            "No raw platform-internal detail",
        ],
        can_view_cost=True,
        can_view_technical=False,
    ),
}


@dataclass(slots=True)
class FilteredWorkflow:
    workflow: WorkflowPacket
    document_access: AccessCounts
    finding_access: AccessCounts
    redactions: list[str]


def get_role_policy(role: Role) -> RolePolicy:
    return ROLE_POLICIES[role]


def filter_workflow(workflow: WorkflowPacket, role: Role) -> FilteredWorkflow:
    policy = ROLE_POLICIES[role]
    visible_documents = [
        document for document in workflow.documents if role in document.allowed_roles
    ]
    visible_doc_ids = {document.id for document in visible_documents}
    redactions: set[str] = set()
    visible_findings = []

    for finding in workflow.findings:
        citation_ids = {citation.doc_id for citation in finding.citations}
        if not citation_ids.issubset(visible_doc_ids):
            continue
        scoped = finding.model_copy(deep=True)
        redacted_fields: list[str] = []
        if scoped.cost_impact_usd is not None and not policy.can_view_cost:
            scoped.cost_impact_usd = None
            redacted_fields.append("cost_impact_usd")
            redactions.add("cost_impact_usd")
        if scoped.technical_detail is not None and not policy.can_view_technical:
            scoped.technical_detail = None
            redacted_fields.append("technical_detail")
            redactions.add("technical_detail")
        scoped.redacted_fields = sorted(set(scoped.redacted_fields + redacted_fields))
        visible_findings.append(scoped)

    scoped_workflow = workflow.model_copy(deep=True)
    scoped_workflow.documents = visible_documents
    scoped_workflow.findings = visible_findings
    return FilteredWorkflow(
        workflow=scoped_workflow,
        document_access=AccessCounts(
            visible=len(visible_documents), total=len(workflow.documents)
        ),
        finding_access=AccessCounts(
            visible=len(visible_findings), total=len(workflow.findings)
        ),
        redactions=sorted(redactions),
    )
