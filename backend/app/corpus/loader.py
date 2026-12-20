"""Synthetic logistics/lease packet loader, token counter and citation guard."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from app.schemas import Citation, Document, DocumentSection, Role, WorkflowPacket

ANCHOR_DOMAIN = "Lease & Facility Onboarding Operations"
DATA_DIR = Path(__file__).resolve().parent / "data"
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def count_tokens(text: str) -> int:
    """Deterministic, dependency-free token approximation for context accounting."""
    return len(TOKEN_RE.findall(text))


_DOCS: list[dict] = [
    {
        "file": "north-harbor-master-lease.md",
        "id": "nh-lease",
        "workflow_id": "WF-2041",
        "name": "North Harbor Master Lease",
        "doc_type": "lease",
        "source_channel": "email",
        "classification": "Confidential · Commercial",
        "allowed_roles": ["domain_ops", "executive"],
        "received_at": "2026-12-14T08:22:00Z",
    },
    {
        "file": "north-harbor-iot-spec.md",
        "id": "nh-iot",
        "workflow_id": "WF-2041",
        "name": "North Harbor Building IoT & Network Spec",
        "doc_type": "iot_spec",
        "source_channel": "api",
        "classification": "Internal · Platform",
        "allowed_roles": ["central_it"],
        "received_at": "2026-12-14T08:24:00Z",
    },
    {
        "file": "north-harbor-onboarding-checklist.md",
        "id": "nh-checklist",
        "workflow_id": "WF-2041",
        "name": "North Harbor Tenant Onboarding Checklist",
        "doc_type": "onboarding_checklist",
        "source_channel": "portal",
        "classification": "Internal · Operations",
        "allowed_roles": ["domain_ops", "central_it", "executive"],
        "received_at": "2026-12-14T08:31:00Z",
    },
    {
        "file": "north-harbor-hvac-work-order.md",
        "id": "nh-work-order",
        "workflow_id": "WF-2041",
        "name": "North Harbor HVAC Controls Work Order",
        "doc_type": "work_order",
        "source_channel": "ftp",
        "classification": "Internal · Facilities",
        "allowed_roles": ["domain_ops", "central_it"],
        "received_at": "2026-12-14T08:35:00Z",
    },
    {
        "file": "riverton-cold-chain-sla.md",
        "id": "rv-sla",
        "workflow_id": "WF-2042",
        "name": "Riverton Cold-Chain SLA",
        "doc_type": "sla",
        "source_channel": "email",
        "classification": "Confidential · Commercial",
        "allowed_roles": ["domain_ops", "executive"],
        "received_at": "2026-12-18T06:10:00Z",
    },
    {
        "file": "riverton-fire-occupancy-permit.md",
        "id": "rv-permit",
        "workflow_id": "WF-2042",
        "name": "Riverton Fire & Occupancy Permit",
        "doc_type": "permit",
        "source_channel": "portal",
        "classification": "Confidential · Regulatory",
        "allowed_roles": ["domain_ops", "executive"],
        "received_at": "2026-12-18T06:14:00Z",
    },
    {
        "file": "southline-ad-group-access-matrix.md",
        "id": "sl-access-matrix",
        "workflow_id": "WF-2043",
        "name": "Southline AD Group Access Matrix",
        "doc_type": "access_matrix",
        "source_channel": "api",
        "classification": "Restricted · Identity",
        "allowed_roles": ["central_it", "executive"],
        "received_at": "2026-12-19T10:02:00Z",
    },
    {
        "file": "southline-cutover-runbook.md",
        "id": "sl-cutover-runbook",
        "workflow_id": "WF-2043",
        "name": "Southline Platform Cutover Runbook",
        "doc_type": "cutover_runbook",
        "source_channel": "api",
        "classification": "Internal · Platform",
        "allowed_roles": ["central_it"],
        "received_at": "2026-12-19T10:05:00Z",
    },
]

_WORKFLOWS: dict[str, dict] = {
    "WF-2041": {
        "name": "North Harbor Logistics Center · Lease & Facility Onboarding",
        "site": "North Harbor Industrial Park, Building B",
        "status": "hitl_review",
        "priority": "P1",
        "sla_due": "2026-12-28",
        "submitted_by": "Lease Administration · email intake",
        "owner_business": "Dana Ruiz · VP, Domain Operations",
        "owner_it": "Priya Nair · Central IT Platform",
        "tags": ["Lease onboarding", "HVAC cutover", "HITL"],
        "created_at": "2026-12-14T08:20:00Z",
        "updated_at": "2026-12-20T09:12:00Z",
    },
    "WF-2042": {
        "name": "Riverton Cold Storage · Life-Safety & SLA Readiness",
        "site": "Riverton Cold Storage Campus, Unit 7",
        "status": "intake",
        "priority": "P0",
        "sla_due": "2026-12-22",
        "submitted_by": "Cold-Chain Operations · portal intake",
        "owner_business": "Marcus Chen · Cold-Chain Operations",
        "owner_it": "Priya Nair · Central IT Platform",
        "tags": ["Life safety", "Permit", "Cold chain"],
        "created_at": "2026-12-18T06:08:00Z",
        "updated_at": "2026-12-20T07:40:00Z",
    },
    "WF-2043": {
        "name": "Southline Cross-Dock · Platform Cutover",
        "site": "Southline Logistics Park, Cross-Dock 3",
        "status": "ready_for_handoff",
        "priority": "P2",
        "sla_due": "2027-01-15",
        "submitted_by": "Identity Governance · API intake",
        "owner_business": "Dana Ruiz · VP, Domain Operations",
        "owner_it": "Priya Nair · Central IT Platform",
        "tags": ["AD governance", "Cutover", "Handoff"],
        "created_at": "2026-12-19T10:00:00Z",
        "updated_at": "2026-12-20T08:55:00Z",
    },
}


def _split_sections(text: str) -> list[DocumentSection]:
    sections: list[DocumentSection] = []
    heading = "Overview"
    buffer: list[str] = []
    for line in text.splitlines():
        match = SECTION_RE.match(line)
        if match:
            body = "\n".join(buffer).strip()
            if body:
                sections.append(DocumentSection(heading=heading, body=body))
            heading = match.group(1).strip()
            buffer = []
        else:
            buffer.append(line)
    body = "\n".join(buffer).strip()
    if body:
        sections.append(DocumentSection(heading=heading, body=body))
    return sections


@lru_cache(maxsize=1)
def _load_catalog() -> tuple[WorkflowPacket, ...]:
    files = sorted(DATA_DIR.glob("*.md"))
    expected = {entry["file"] for entry in _DOCS}
    if {path.name for path in files} != expected:
        raise RuntimeError("Corpus data files do not match the document manifest")

    documents_by_workflow: dict[str, list[Document]] = {wid: [] for wid in _WORKFLOWS}
    for entry in _DOCS:
        path = DATA_DIR / entry["file"]
        text = path.read_text(encoding="utf-8")
        document = Document(
            id=entry["id"],
            name=entry["name"],
            doc_type=entry["doc_type"],
            source_channel=entry["source_channel"],
            classification=entry["classification"],
            allowed_roles=[Role(role) for role in entry["allowed_roles"]],
            sections=_split_sections(text),
            token_count=count_tokens(text),
            received_at=datetime.fromisoformat(entry["received_at"].replace("Z", "+00:00")),
            checksum=hashlib.sha256(text.encode("utf-8")).hexdigest()[:12],
        )
        documents_by_workflow[entry["workflow_id"]].append(document)

    workflows: list[WorkflowPacket] = []
    for workflow_id, meta in _WORKFLOWS.items():
        documents = documents_by_workflow[workflow_id]
        channels = list(dict.fromkeys(doc.source_channel for doc in documents))
        workflows.append(
            WorkflowPacket(
                id=workflow_id,
                name=meta["name"],
                anchor_domain=ANCHOR_DOMAIN,
                site=meta["site"],
                status=meta["status"],
                priority=meta["priority"],
                sla_due=meta["sla_due"],
                submitted_by=meta["submitted_by"],
                intake_channels=channels,
                owner_business=meta["owner_business"],
                owner_it=meta["owner_it"],
                tags=meta["tags"],
                documents=documents,
                findings=[],
                created_at=datetime.fromisoformat(meta["created_at"].replace("Z", "+00:00")),
                updated_at=datetime.fromisoformat(meta["updated_at"].replace("Z", "+00:00")),
            )
        )
    return tuple(workflows)


def list_workflows() -> list[WorkflowPacket]:
    return [workflow.model_copy(deep=True) for workflow in _load_catalog()]


def get_workflow(workflow_id: str) -> WorkflowPacket | None:
    for workflow in _load_catalog():
        if workflow.id == workflow_id:
            return workflow.model_copy(deep=True)
    return None


def total_documents() -> int:
    return sum(len(workflow.documents) for workflow in _load_catalog())


def find_document(workflow: WorkflowPacket, doc_id: str) -> Document:
    for document in workflow.documents:
        if document.id == doc_id:
            return document
    raise KeyError(f"Unknown document {doc_id!r} in {workflow.id}")


def document_text(document: Document) -> str:
    return "\n\n".join(f"## {section.heading}\n{section.body}" for section in document.sections)


def make_citation(workflow: WorkflowPacket, doc_id: str, section: str, quote: str) -> Citation:
    """Build a citation only when the exact quote is present in the named section."""
    document = find_document(workflow, doc_id)
    match = next((item for item in document.sections if item.heading == section), None)
    if match is None:
        raise ValueError(f"Section {section!r} not found in {doc_id!r}")
    if quote not in match.body:
        raise ValueError(f"Quote is not verbatim in {doc_id!r} / {section!r}: {quote[:60]!r}")
    return Citation(
        doc_id=document.id,
        doc_name=document.name,
        section=match.heading,
        exact_quote=quote,
    )
