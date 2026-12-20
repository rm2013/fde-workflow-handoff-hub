"""SubQ Savant full-context client, with a deterministic offline mock."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from time import perf_counter
from typing import Any

import httpx

from app.config import Settings
from app.corpus.loader import count_tokens, document_text, make_citation
from app.schemas import (
    Citation,
    Finding,
    FindingKind,
    FindingRoute,
    Severity,
    WorkflowPacket,
)

JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


class SubQError(RuntimeError):
    """Base class for SubQ integration failures."""


class SubQUnavailable(SubQError):
    """The live API cannot be reached or is not configured."""


class SubQResponseError(SubQError):
    """The live API responded, but not with a usable finding payload."""


@dataclass(slots=True)
class SemanticRun:
    findings: list[Finding]
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    latency_ms: int
    calls: int = 1


@dataclass(slots=True)
class LLMResponse:
    content: str
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    latency_ms: int


@dataclass(slots=True)
class RetrievedChunk:
    id: str
    doc_id: str
    doc_name: str
    section: str
    text: str
    tokens: int
    score: float = 0.0


_SEMANTIC_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "WF-2041": [
        {
            "slug": "NOTICE",
            "code": "SEM-NOTICE-CONFLICT",
            "title": "Landlord notice period is below the lease minimum",
            "detail": (
                "The lease requires 48 hours' notice before interrupting base-building systems, while "
                "the HVAC controls work order plans only 4 hours. The cutover would breach the notice "
                "clause unless landlord consent is documented."
            ),
            "severity": "high",
            "confidence": 0.93,
            "citations": [
                (
                    "nh-lease",
                    "Landlord Access",
                    "Landlord shall receive at least forty-eight (48) hours' prior written notice before any interruption to base-building systems, including HVAC controls.",
                ),
                (
                    "nh-work-order",
                    "Schedule and Notice",
                    "Only four (4) hours' notice will be provided to the landlord's engineering desk.",
                ),
            ],
            "recommended_action": (
                "Hold the cutover until landlord acknowledgement is attached, or reschedule outside "
                "the notice requirement."
            ),
            "reviewer_group": "Facilities & Lease Admin",
            "cost_impact_usd": 18500.0,
            "technical_detail": (
                "The controls outage affects the BMS supervisory layer and rooftop telemetry during "
                "the 02:00-05:00 window."
            ),
        },
        {
            "slug": "VLAN",
            "code": "SEM-VLAN-CONFLICT",
            "title": "BMS controller is assigned to the wrong VLAN",
            "detail": (
                "The IoT specification pins building management systems to VLAN 140, but the work "
                "order instructs the vendor to connect the BMS controller to VLAN 120."
            ),
            "severity": "high",
            "confidence": 0.88,
            "citations": [
                (
                    "nh-iot",
                    "Network Segmentation",
                    "Building management systems must remain on VLAN 140.",
                ),
                (
                    "nh-work-order",
                    "Scope of Work",
                    "Vendor technicians will connect the BMS controller to VLAN 120.",
                ),
            ],
            "recommended_action": (
                "Require Northstar Controls to correct the work order to VLAN 140 and re-run the "
                "network pre-check."
            ),
            "reviewer_group": "Central IT Network Engineering",
            "cost_impact_usd": 24000.0,
            "technical_detail": (
                "VLAN 120 is outside the approved BMS segmentation. The change would bypass the "
                "building control isolation boundary."
            ),
        },
        {
            "slug": "OCCUPANCY",
            "code": "SEM-OCCUPANCY-EDGE",
            "title": "Planned occupancy may exceed the leased capacity",
            "detail": (
                "The lease states a maximum of 150 personnel across all shifts, while the onboarding "
                "checklist plans 180 for the first shift. The documents may be measuring headcount "
                "and simultaneous occupancy differently, so a domain reviewer must confirm."
            ),
            "severity": "medium",
            "confidence": 0.72,
            "citations": [
                (
                    "nh-lease",
                    "Premises and Occupancy",
                    "The premises are approved for a maximum occupancy of 150 personnel across all shifts.",
                ),
                (
                    "nh-checklist",
                    "Staffing and Occupancy",
                    "Planned peak occupancy for the first shift is 180 personnel.",
                ),
            ],
            "recommended_action": (
                "Domain Ops to confirm whether 180 is a headcount target or simultaneous occupancy, "
                "then reconcile with the certificate of occupancy before badge activation."
            ),
            "reviewer_group": "Anchor Domain Ops",
            "cost_impact_usd": None,
            "technical_detail": None,
        },
    ],
    "WF-2042": [
        {
            "slug": "AMMONIA",
            "code": "SEM-AMMONIA-CONFLICT",
            "title": "SLA assumes an ammonia loop the permit prohibits",
            "detail": (
                "The fire and occupancy permit prohibits ammonia-based refrigeration in the occupied "
                "envelope, but the cold-chain SLA requires quarterly service of an ammonia loop. The "
                "loop may serve an unoccupied plant area, but that boundary is not documented."
            ),
            "severity": "critical",
            "confidence": 0.91,
            "citations": [
                (
                    "rv-permit",
                    "Occupancy Conditions",
                    "No ammonia-based refrigeration is permitted in the occupied envelope.",
                ),
                (
                    "rv-sla",
                    "Temperature Control",
                    "The ammonia refrigeration loop must be serviced quarterly by a licensed contractor.",
                ),
            ],
            "recommended_action": (
                "Fire marshal and Cold-Chain Ops to confirm the ammonia loop boundary and document "
                "a variance if any portion serves the occupied envelope."
            ),
            "reviewer_group": "Life-Safety & Cold-Chain Ops",
            "cost_impact_usd": 42000.0,
            "technical_detail": (
                "The permit condition is tied to the occupied envelope. Verify loop isolation valves "
                "and the refrigerant detection zone map before service."
            ),
        },
        {
            "slug": "OCCUPANCY",
            "code": "SEM-OCCUPANCY-EDGE",
            "title": "Technician headcount may exceed the occupant load",
            "detail": (
                "Three shifts of 45 technicians total 135 people, above the 120-person approved "
                "occupant load. Shifts may not overlap, so this is routed to a human rather than "
                "treated as a hard violation."
            ),
            "severity": "medium",
            "confidence": 0.69,
            "citations": [
                (
                    "rv-permit",
                    "Occupancy Conditions",
                    "Maximum approved occupant load: 120 persons.",
                ),
                ("rv-sla", "Staffing", "Operations plan provides three shifts of 45 technicians."),
            ],
            "recommended_action": (
                "Confirm simultaneous peak occupancy with shift overlap, then update the staffing "
                "plan or obtain a revised occupancy permit."
            ),
            "reviewer_group": "Anchor Domain Ops",
            "cost_impact_usd": None,
            "technical_detail": None,
        },
    ],
    "WF-2043": [
        {
            "slug": "STANDING-ADMIN",
            "code": "SEM-STANDING-ADMIN",
            "title": "Standing admin access blocks the cutover precondition",
            "detail": (
                "The runbook requires all standing privileged access to be removed before the change "
                "window, but the access matrix shows three standing platform administrators, including "
                "a vendor contractor."
            ),
            "severity": "high",
            "confidence": 0.92,
            "citations": [
                (
                    "sl-cutover-runbook",
                    "Preconditions",
                    "Precondition: all standing privileged access must be removed before the change window opens.",
                ),
                (
                    "sl-access-matrix",
                    "Privileged Access",
                    "SG-SL-Platform-Admin has three standing members, including vendor contractor Jordan Miller.",
                ),
            ],
            "recommended_action": (
                "Remove standing admin membership or attach a documented temporary-access exception "
                "before cutover."
            ),
            "reviewer_group": "Identity Governance",
            "cost_impact_usd": 30000.0,
            "technical_detail": (
                "Standing platform admin during a network cutover permits unmanaged configuration "
                "changes and weakens rollback attribution."
            ),
        },
        {
            "slug": "DOMAIN-OPS-READ",
            "code": "SEM-DOMAIN-OPS-READ",
            "title": "Domain Ops lacks required cutover read access",
            "detail": (
                "The runbook requires Domain Ops to have dashboard read access before start, but the "
                "access matrix says the operations read group excludes the Domain Ops distribution group."
            ),
            "severity": "high",
            "confidence": 0.87,
            "citations": [
                (
                    "sl-cutover-runbook",
                    "Preconditions",
                    "Domain Ops must have read access to the cutover dashboard before start.",
                ),
                (
                    "sl-access-matrix",
                    "Privileged Access",
                    "SG-SL-Ops-Read membership excludes the Domain Ops team distribution group.",
                ),
            ],
            "recommended_action": (
                "Provision SG-SL-Ops-Read to the Domain Ops distribution group before the change bridge."
            ),
            "reviewer_group": "Identity Governance",
            "cost_impact_usd": None,
            "technical_detail": None,
        },
        {
            "slug": "BREAKGLASS",
            "code": "SEM-BREAKGLASS-EDGE",
            "title": "Break-glass membership may violate the incident-only policy",
            "detail": (
                "Two standing break-glass members are recorded while the runbook expects empty "
                "membership outside an incident. The matrix does not say whether these are on-call "
                "approvers or standing accounts."
            ),
            "severity": "medium",
            "confidence": 0.73,
            "citations": [
                (
                    "sl-cutover-runbook",
                    "Preconditions",
                    "Break-glass membership is expected to be empty outside an approved incident.",
                ),
                (
                    "sl-access-matrix",
                    "Break-Glass Policy",
                    "Break-glass group SG-SL-BreakGlass has two standing members.",
                ),
            ],
            "recommended_action": (
                "Identity Governance to confirm whether the two members are on-call approvers or "
                "standing accounts, and clear standing membership if confirmed."
            ),
            "reviewer_group": "Identity Governance",
            "cost_impact_usd": None,
            "technical_detail": None,
        },
    ],
}


def mock_semantic_findings(workflow: WorkflowPacket) -> list[Finding]:
    findings: list[Finding] = []
    for template in _SEMANTIC_TEMPLATES.get(workflow.id, []):
        citations = [
            make_citation(workflow, doc_id, section, quote)
            for doc_id, section, quote in template["citations"]
        ]
        confidence = float(template["confidence"])
        findings.append(
            Finding(
                id=f"SEM-{workflow.id}-{template['slug']}",
                code=template["code"],
                title=template["title"],
                detail=template["detail"],
                kind=FindingKind.semantic,
                severity=Severity(template["severity"]),
                confidence_score=confidence,
                citations=citations,
                route=(
                    FindingRoute.auto_approved
                    if confidence >= 0.80
                    else FindingRoute.hitl_queue
                ),
                recommended_action=template["recommended_action"],
                reviewer_group=template["reviewer_group"],
                cost_impact_usd=template["cost_impact_usd"],
                technical_detail=template["technical_detail"],
            )
        )
    return findings


class SubQClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def available(self) -> bool:
        return self.settings.subq_configured and not self.settings.mock_mode

    def _documents_block(self, workflow: WorkflowPacket) -> str:
        blocks = []
        for document in workflow.documents:
            blocks.append(
                f'<document id="{document.id}" name="{document.name}" type="{document.doc_type}" '
                f'channel="{document.source_channel}" classification="{document.classification}">\n'
                f"{document_text(document)}\n</document>"
            )
        return "\n\n".join(blocks)

    def _system_prompt(self, workflow: WorkflowPacket) -> str:
        return (
            "You are SubQ Savant, a semantic reconciliation engine for enterprise logistics "
            "real-estate workflows. Compare every document in the full packet. Return ONLY a JSON "
            'object shaped as {"findings": [...]}.\n\n'
            "Each finding must include: code, title, detail, severity (critical|high|medium|low), "
            "confidence_score (0..1), recommended_action, reviewer_group, citations, and optional "
            "cost_impact_usd or technical_detail.\n"
            "Each citation must include doc_id, doc_name, section and exact_quote. exact_quote must be "
            "copied verbatim from that document section. Do not invent documents or quotes. If a claim "
            "cannot be grounded in at least one exact quote, omit it. Focus on cross-document "
            "contradictions and ambiguities; deterministic date, field-presence and AD authorization "
            "checks are handled elsewhere.\n\n"
            f"<packet id=\"{workflow.id}\" site=\"{workflow.site}\">\n"
            f"{self._documents_block(workflow)}\n"
            "</packet>"
        )

    async def _chat(self, messages: list[dict[str, str]]) -> LLMResponse:
        if not self.settings.subq_configured:
            raise SubQUnavailable(
                "SUBQ_API_KEY is not configured. Set it or run with MOCK_MODE=true."
            )
        payload = {
            "model": self.settings.subq_model,
            "messages": messages,
            "temperature": 0,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.subq_api_key}",
            "Content-Type": "application/json",
        }
        started = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.settings.subq_timeout_seconds) as client:
                response = await client.post(
                    f"{self.settings.subq_base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise SubQUnavailable(f"SubQ API request failed: {exc}") from exc
        latency_ms = int((perf_counter() - started) * 1000)
        if response.status_code >= 400:
            raise SubQUnavailable(
                f"SubQ API returned HTTP {response.status_code}: {response.text[:240]}"
            )
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise SubQResponseError("SubQ API returned an unexpected completion payload") from exc

        usage = data.get("usage") or {}
        prompt_details = usage.get("prompt_tokens_details") or {}
        input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        cached_tokens = int(
            prompt_details.get("cached_tokens")
            or usage.get("cache_read_input_tokens")
            or 0
        )
        output_tokens = int(
            usage.get("completion_tokens") or usage.get("output_tokens") or 0
        )
        if input_tokens == 0:
            input_tokens = count_tokens("\n".join(message["content"] for message in messages))
        if output_tokens == 0:
            output_tokens = count_tokens(str(content))
        return LLMResponse(
            content=str(content),
            input_tokens=input_tokens,
            cached_tokens=min(cached_tokens, input_tokens),
            output_tokens=output_tokens,
            latency_ms=latency_ms,
        )

    def _extract_payload(self, content: str) -> list[dict[str, Any]]:
        match = JSON_BLOCK_RE.search(content)
        cleaned = match.group(1).strip() if match else content.strip()
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            start = min(
                [index for index in (cleaned.find("{"), cleaned.find("[")) if index >= 0],
                default=-1,
            )
            if start < 0:
                raise SubQResponseError("SubQ response did not contain JSON")
            end = max(cleaned.rfind("}"), cleaned.rfind("]"))
            if end <= start:
                raise SubQResponseError("SubQ response contained incomplete JSON")
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as exc:
                raise SubQResponseError("SubQ response contained invalid JSON") from exc
        if isinstance(parsed, dict):
            raw_findings = parsed.get("findings", [])
        elif isinstance(parsed, list):
            raw_findings = parsed
        else:
            raw_findings = []
        return [item for item in raw_findings if isinstance(item, dict)]

    def _parse_findings(
        self,
        workflow: WorkflowPacket,
        content: str,
        *,
        id_prefix: str,
        allowed_doc_ids: set[str] | None = None,
    ) -> list[Finding]:
        documents_by_id = {document.id: document for document in workflow.documents}
        documents_by_name = {document.name.lower(): document for document in workflow.documents}
        findings: list[Finding] = []
        for index, raw in enumerate(self._extract_payload(content), start=1):
            citations: list[Citation] = []
            for raw_citation in raw.get("citations") or []:
                if not isinstance(raw_citation, dict):
                    continue
                key = str(raw_citation.get("doc_id") or raw_citation.get("doc_name") or "")
                document = documents_by_id.get(key) or documents_by_name.get(key.lower())
                if document is None:
                    continue
                if allowed_doc_ids is not None and document.id not in allowed_doc_ids:
                    continue
                quote = str(
                    raw_citation.get("exact_quote") or raw_citation.get("quote") or ""
                ).strip()
                if not quote:
                    continue
                section = str(raw_citation.get("section") or "").strip()
                matching_section = next(
                    (
                        item
                        for item in document.sections
                        if item.heading == section and quote in item.body
                    ),
                    None,
                )
                if matching_section is None:
                    matching_section = next(
                        (item for item in document.sections if quote in item.body), None
                    )
                if matching_section is None:
                    continue
                citations.append(
                    Citation(
                        doc_id=document.id,
                        doc_name=document.name,
                        section=matching_section.heading,
                        exact_quote=quote,
                    )
                )
            if not citations:
                continue

            try:
                confidence = float(
                    raw.get("confidence_score", raw.get("confidence", 0.5))
                )
            except (TypeError, ValueError):
                confidence = 0.5
            confidence = min(max(confidence, 0.0), 1.0)
            severity_raw = str(raw.get("severity", "medium")).lower()
            severity = Severity(severity_raw) if severity_raw in Severity._value2member_map_ else Severity.medium
            cost = raw.get("cost_impact_usd")
            try:
                cost_value = float(cost) if cost is not None else None
            except (TypeError, ValueError):
                cost_value = None
            technical = raw.get("technical_detail")
            findings.append(
                Finding(
                    id=str(raw.get("id") or f"{id_prefix}-{index}"),
                    code=str(raw.get("code") or f"SEM-{workflow.id}-{index}"),
                    title=str(raw.get("title") or "Semantic reconciliation finding"),
                    detail=str(raw.get("detail") or raw.get("rationale") or "Review the cited evidence."),
                    kind=FindingKind.semantic,
                    severity=severity,
                    confidence_score=confidence,
                    citations=citations,
                    route=(
                        FindingRoute.auto_approved
                        if confidence >= 0.80
                        else FindingRoute.hitl_queue
                    ),
                    recommended_action=str(
                        raw.get("recommended_action")
                        or "Route to the anchor-domain reviewer for validation."
                    ),
                    reviewer_group=str(raw.get("reviewer_group") or "Anchor Domain Ops"),
                    cost_impact_usd=cost_value,
                    technical_detail=str(technical) if technical else None,
                )
            )
        return findings

    async def reconcile_full_context(self, workflow: WorkflowPacket) -> SemanticRun:
        if self.settings.mock_mode:
            findings = mock_semantic_findings(workflow)
            corpus_tokens = sum(document.token_count for document in workflow.documents)
            input_tokens = corpus_tokens + 340
            cached_tokens = int(input_tokens * self.settings.mock_cache_hit_rate)
            output_tokens = sum(
                120 + (40 * len(finding.citations)) for finding in findings
            )
            return SemanticRun(
                findings=findings,
                input_tokens=input_tokens,
                cached_tokens=cached_tokens,
                output_tokens=output_tokens,
                latency_ms=180 + (input_tokens // 7) + (len(findings) * 65),
                calls=1,
            )

        response = await self._chat(
            [
                {"role": "system", "content": self._system_prompt(workflow)},
                {
                    "role": "user",
                    "content": (
                        f"Reconcile packet {workflow.id} for semantic contradictions. "
                        "Return only grounded findings with verbatim citations."
                    ),
                },
            ]
        )
        findings = self._parse_findings(
            workflow, response.content, id_prefix=f"LIVE-{workflow.id}"
        )
        return SemanticRun(
            findings=findings,
            input_tokens=response.input_tokens,
            cached_tokens=response.cached_tokens,
            output_tokens=response.output_tokens,
            latency_ms=response.latency_ms,
            calls=1,
        )

    async def answer_from_chunks(
        self,
        workflow: WorkflowPacket,
        query: str,
        chunks: list[RetrievedChunk],
    ) -> SemanticRun:
        """RAG-generation path used by the live A/B benchmark."""
        if self.settings.mock_mode:
            candidates = mock_semantic_findings(workflow)
            query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
            chosen = max(
                candidates,
                key=lambda finding: len(
                    query_terms
                    & set(
                        re.findall(
                            r"[a-z0-9]+",
                            f"{finding.title} {finding.detail}".lower(),
                        )
                    )
                ),
                default=None,
            )
            if chosen is None:
                return SemanticRun([], 0, 0, 0, 0, calls=1)
            retrieved_ids = {chunk.doc_id for chunk in chunks}
            citations = [
                citation for citation in chosen.citations if citation.doc_id in retrieved_ids
            ] or [
                Citation(
                    doc_id=chunks[0].doc_id,
                    doc_name=chunks[0].doc_name,
                    section=chunks[0].section,
                    exact_quote=chunks[0].text,
                )
            ] if chunks else []
            if not citations:
                return SemanticRun([], 0, 0, 0, 0, calls=1)
            confidence = 0.62 if len(citations) < len(chosen.citations) else 0.84
            finding = chosen.model_copy(
                update={
                    "id": f"RAG-{workflow.id}-1",
                    "citations": citations,
                    "confidence_score": confidence,
                    "route": (
                        FindingRoute.auto_approved
                        if confidence >= 0.80
                        else FindingRoute.hitl_queue
                    ),
                    "cost_impact_usd": None,
                    "technical_detail": None,
                }
            )
            return SemanticRun(
                findings=[finding],
                input_tokens=sum(chunk.tokens for chunk in chunks) + 180,
                cached_tokens=60,
                output_tokens=180,
                latency_ms=220 + (sum(chunk.tokens for chunk in chunks) // 9),
                calls=1,
            )

        chunk_block = "\n\n".join(
            f'<chunk id="{chunk.id}" doc_id="{chunk.doc_id}" doc_name="{chunk.doc_name}" '
            f'section="{chunk.section}">\n{chunk.text}\n</chunk>'
            for chunk in chunks
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "Answer the analyst question using ONLY the retrieved chunks. Return ONLY JSON "
                    'shaped as {"findings": [...]}. Each finding needs code, title, detail, severity, '
                    "confidence_score, recommended_action, reviewer_group and citations. A citation "
                    "must repeat doc_id, doc_name, section and a verbatim exact_quote from a chunk. "
                    "Omit any claim that is not grounded in a retrieved chunk."
                ),
            },
            {
                "role": "user",
                "content": f"Question: {query}\n\n<retrieved>\n{chunk_block}\n</retrieved>",
            },
        ]
        response = await self._chat(messages)
        findings = self._parse_findings(
            workflow,
            response.content,
            id_prefix=f"RAG-{workflow.id}",
            allowed_doc_ids={chunk.doc_id for chunk in chunks},
        )
        return SemanticRun(
            findings=findings,
            input_tokens=response.input_tokens,
            cached_tokens=response.cached_tokens,
            output_tokens=response.output_tokens,
            latency_ms=response.latency_ms,
            calls=1,
        )
