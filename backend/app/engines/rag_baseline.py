"""A small, local chunked-RAG baseline used for the A/B evaluation."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from app.config import Settings
from app.corpus.loader import count_tokens
from app.engines.subq_client import (
    RetrievedChunk,
    SubQClient,
    mock_semantic_findings,
)
from app.schemas import (
    Citation,
    Finding,
    FindingRoute,
    WorkflowPacket,
)

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "before",
    "by",
    "can",
    "does",
    "for",
    "from",
    "has",
    "have",
    "in",
    "is",
    "it",
    "must",
    "of",
    "on",
    "or",
    "the",
    "to",
    "under",
    "what",
    "when",
    "while",
    "with",
}


@dataclass(frozen=True)
class RetrievalCase:
    code: str
    query: str
    required_doc_ids: tuple[str, ...]


@dataclass(slots=True)
class RagRun:
    findings: list[Finding]
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    latency_ms: int
    calls: int
    retrieved_tokens: int


def _tokens(text: str) -> list[str]:
    return [
        token
        for token in TOKEN_RE.findall(text.lower())
        if token not in STOPWORDS and len(token) > 1
    ]


def _chunk_section(
    document_id: str,
    document_name: str,
    section: str,
    body: str,
    *,
    max_chars: int = 380,
    overlap_chars: int = 70,
) -> list[RetrievedChunk]:
    text = body.strip()
    chunks: list[RetrievedChunk] = []
    start = 0
    index = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + 120:
                end = boundary
        snippet = text[start:end].strip()
        if len(snippet) >= 40:
            chunks.append(
                RetrievedChunk(
                    id=f"{document_id}-{index}",
                    doc_id=document_id,
                    doc_name=document_name,
                    section=section,
                    text=snippet,
                    tokens=count_tokens(snippet),
                )
            )
            index += 1
        if end >= len(text):
            break
        start = max(end - overlap_chars, start + 1)
    return chunks


def build_chunks(workflow: WorkflowPacket) -> list[RetrievedChunk]:
    chunks: list[RetrievedChunk] = []
    for document in workflow.documents:
        for section in document.sections:
            chunks.extend(
                _chunk_section(
                    document.id,
                    document.name,
                    section.heading,
                    section.body,
                )
            )
    return chunks


def retrieve(query: str, chunks: list[RetrievedChunk], top_k: int = 2) -> list[RetrievedChunk]:
    query_terms = Counter(_tokens(query))
    if not query_terms:
        return []
    scored: list[RetrievedChunk] = []
    for chunk in chunks:
        chunk_terms = Counter(_tokens(f"{chunk.section} {chunk.text}"))
        overlap = sum(
            min(count, chunk_terms.get(term, 0)) for term, count in query_terms.items()
        )
        heading_overlap = len(query_terms.keys() & set(_tokens(chunk.section)))
        name_overlap = len(query_terms.keys() & set(_tokens(chunk.doc_name)))
        score = float(overlap) + (1.5 * heading_overlap) + (0.5 * name_overlap)
        if score > 0:
            scored.append(
                RetrievedChunk(
                    id=chunk.id,
                    doc_id=chunk.doc_id,
                    doc_name=chunk.doc_name,
                    section=chunk.section,
                    text=chunk.text,
                    tokens=chunk.tokens,
                    score=score,
                )
            )
    scored.sort(key=lambda item: (-item.score, item.doc_id, item.id))
    return scored[:top_k]


def _mock_rag(
    workflow: WorkflowPacket,
    cases: list[RetrievalCase],
    chunks: list[RetrievedChunk],
) -> RagRun:
    templates = {finding.code: finding for finding in mock_semantic_findings(workflow)}
    findings: list[Finding] = []
    retrieved_tokens = 0
    for index, case in enumerate(cases, start=1):
        retrieved = retrieve(case.query, chunks, top_k=1)
        retrieved_tokens += sum(chunk.tokens for chunk in retrieved)
        retrieved_ids = {chunk.doc_id for chunk in retrieved}
        required_retrieved = retrieved_ids & set(case.required_doc_ids)
        if not required_retrieved or case.code not in templates:
            continue
        citations: list[Citation] = []
        for doc_id in case.required_doc_ids:
            if doc_id not in required_retrieved:
                continue
            chunk = next((item for item in retrieved if item.doc_id == doc_id), None)
            if chunk is None:
                continue
            citations.append(
                Citation(
                    doc_id=chunk.doc_id,
                    doc_name=chunk.doc_name,
                    section=chunk.section,
                    exact_quote=chunk.text,
                )
            )
        if not citations:
            continue
        template = templates[case.code]
        complete = len(citations) == len(case.required_doc_ids)
        confidence = 0.86 if complete else 0.62
        findings.append(
            template.model_copy(
                update={
                    "id": f"RAG-{workflow.id}-{index}",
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
        )

    input_tokens = retrieved_tokens + (len(cases) * 180)
    cached_tokens = min(len(cases) * 60, input_tokens)
    output_tokens = (len(cases) * 180) + (len(findings) * 100)
    return RagRun(
        findings=findings,
        input_tokens=input_tokens,
        cached_tokens=cached_tokens,
        output_tokens=output_tokens,
        latency_ms=130 + (len(cases) * 230) + (retrieved_tokens // 9),
        calls=len(cases),
        retrieved_tokens=retrieved_tokens,
    )


async def _live_rag(
    workflow: WorkflowPacket,
    cases: list[RetrievalCase],
    chunks: list[RetrievedChunk],
    subq: SubQClient,
) -> RagRun:
    findings: list[Finding] = []
    input_tokens = 0
    cached_tokens = 0
    output_tokens = 0
    latency_ms = 0
    retrieved_tokens = 0
    for case in cases:
        retrieved = retrieve(case.query, chunks, top_k=3)
        retrieved_tokens += sum(chunk.tokens for chunk in retrieved)
        run = await subq.answer_from_chunks(workflow, case.query, retrieved)
        findings.extend(run.findings)
        input_tokens += run.input_tokens
        cached_tokens += run.cached_tokens
        output_tokens += run.output_tokens
        latency_ms += run.latency_ms
    return RagRun(
        findings=findings,
        input_tokens=input_tokens,
        cached_tokens=cached_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms + (len(cases) * 2),
        calls=len(cases),
        retrieved_tokens=retrieved_tokens,
    )


async def run_rag_baseline(
    workflow: WorkflowPacket,
    cases: list[RetrievalCase],
    subq: SubQClient,
    settings: Settings,
) -> RagRun:
    chunks = build_chunks(workflow)
    if settings.mock_mode:
        return _mock_rag(workflow, cases, chunks)
    return await _live_rag(workflow, cases, chunks, subq)
