"""Golden-dataset A/B evaluation: SubQ full context vs chunked RAG."""

from __future__ import annotations

from datetime import datetime, timezone

from app.config import Settings
from app.engines.rag_baseline import RetrievalCase, run_rag_baseline
from app.engines.subq_client import SubQClient
from app.schemas import (
    ContextEconomics,
    EvalComparison,
    EvalDeltas,
    EvalResult,
    WorkflowPacket,
)

GOLDEN_DATASET: dict[str, list[RetrievalCase]] = {
    "WF-2041": [
        RetrievalCase(
            code="SEM-NOTICE-CONFLICT",
            query="Does the HVAC work order notice meet the lease notice requirement for base-building interruptions?",
            required_doc_ids=("nh-lease", "nh-work-order"),
        ),
        RetrievalCase(
            code="SEM-VLAN-CONFLICT",
            query="Is the BMS controller on the approved IoT network VLAN?",
            required_doc_ids=("nh-iot", "nh-work-order"),
        ),
        RetrievalCase(
            code="SEM-OCCUPANCY-EDGE",
            query="Does planned first-shift occupancy exceed the leased premises capacity?",
            required_doc_ids=("nh-lease", "nh-checklist"),
        ),
    ],
    "WF-2042": [
        RetrievalCase(
            code="SEM-AMMONIA-CONFLICT",
            query="Is ammonia refrigeration permitted and serviced under the occupancy permit?",
            required_doc_ids=("rv-sla", "rv-permit"),
        ),
        RetrievalCase(
            code="SEM-OCCUPANCY-EDGE",
            query="Does the three-shift technician plan fit the approved occupant load?",
            required_doc_ids=("rv-sla", "rv-permit"),
        ),
    ],
    "WF-2043": [
        RetrievalCase(
            code="SEM-STANDING-ADMIN",
            query="Can cutover start while standing privileged access remains?",
            required_doc_ids=("sl-cutover-runbook", "sl-access-matrix"),
        ),
        RetrievalCase(
            code="SEM-DOMAIN-OPS-READ",
            query="Does Domain Ops have required read access to the cutover dashboard?",
            required_doc_ids=("sl-cutover-runbook", "sl-access-matrix"),
        ),
        RetrievalCase(
            code="SEM-BREAKGLASS-EDGE",
            query="Is break-glass membership within policy outside an incident?",
            required_doc_ids=("sl-cutover-runbook", "sl-access-matrix"),
        ),
    ],
}


def token_cost(
    input_tokens: int,
    cached_tokens: int,
    output_tokens: int,
    settings: Settings,
) -> float:
    cached = min(max(cached_tokens, 0), max(input_tokens, 0))
    uncached = max(input_tokens - cached, 0)
    cost = (
        (uncached / 1_000_000) * settings.input_price_per_million
        + (cached / 1_000_000) * settings.cached_input_price_per_million
        + (output_tokens / 1_000_000) * settings.output_price_per_million
    )
    return round(cost, 8)


def _support(finding_code: str, cited_doc_ids: set[str], cases: list[RetrievalCase]) -> float:
    case = next((item for item in cases if item.code == finding_code), None)
    if case is None:
        return 0.0
    required = set(case.required_doc_ids)
    return len(cited_doc_ids & required) / len(required)


def _metrics(findings, cases: list[RetrievalCase]) -> tuple[float, float, int]:
    case_codes = {case.code for case in cases}
    matched = {finding.code for finding in findings if finding.code in case_codes}
    recall = len(matched) / len(cases) if cases else 0.0
    supports = [
        (_support(finding.code, {citation.doc_id for citation in finding.citations}, cases), finding)
        for finding in findings
        if finding.code in case_codes
    ]
    grounding = (
        sum(support for support, _ in supports) / len(supports) if supports else 0.0
    )
    passed = len(
        {
            finding.code
            for support, finding in supports
            if support >= 0.999
        }
    )
    return round(recall, 4), round(grounding, 4), passed


async def run_evaluation(
    workflow: WorkflowPacket,
    subq: SubQClient,
    settings: Settings,
) -> EvalComparison:
    cases = GOLDEN_DATASET.get(workflow.id, [])
    if not cases:
        raise ValueError(f"No golden dataset is registered for {workflow.id}")

    full_run = await subq.reconcile_full_context(workflow)
    rag_run = await run_rag_baseline(workflow, cases, subq, settings)

    full_recall, full_grounding, full_passed = _metrics(full_run.findings, cases)
    rag_recall, rag_grounding, rag_passed = _metrics(rag_run.findings, cases)

    full_cost = token_cost(
        full_run.input_tokens,
        full_run.cached_tokens,
        full_run.output_tokens,
        settings,
    )
    rag_cost = token_cost(
        rag_run.input_tokens,
        rag_run.cached_tokens,
        rag_run.output_tokens,
        settings,
    )
    corpus_tokens = sum(document.token_count for document in workflow.documents)
    full_cache_rate = (
        full_run.cached_tokens / full_run.input_tokens if full_run.input_tokens else 0.0
    )
    rag_cache_rate = (
        rag_run.cached_tokens / rag_run.input_tokens if rag_run.input_tokens else 0.0
    )
    uncached_full_cost = (
        (full_run.input_tokens / 1_000_000) * settings.input_price_per_million
        + (full_run.output_tokens / 1_000_000) * settings.output_price_per_million
    )
    cache_savings = round(max(uncached_full_cost - full_cost, 0.0), 8)
    projected_runs = 500

    result_full = EvalResult(
        engine="subq_full_context",
        recall=full_recall,
        grounding=full_grounding,
        latency_ms=full_run.latency_ms,
        cost_usd=full_cost,
        input_tokens=full_run.input_tokens,
        cached_tokens=full_run.cached_tokens,
        output_tokens=full_run.output_tokens,
        cache_hit_rate=round(full_cache_rate, 4),
        cases_passed=full_passed,
        cases_total=len(cases),
        notes=(
            "SubQ Savant full-packet reconciliation. "
            + (
                "Mock latency and cache reuse are simulated from the packet token count."
                if settings.mock_mode
                else "Latency is measured; cached tokens come from the API usage payload."
            )
        ),
    )
    result_rag = EvalResult(
        engine="chunked_rag",
        recall=rag_recall,
        grounding=rag_grounding,
        latency_ms=rag_run.latency_ms,
        cost_usd=rag_cost,
        input_tokens=rag_run.input_tokens,
        cached_tokens=rag_run.cached_tokens,
        output_tokens=rag_run.output_tokens,
        cache_hit_rate=round(rag_cache_rate, 4),
        cases_passed=rag_passed,
        cases_total=len(cases),
        notes=(
            f"Chunked retrieval over {rag_run.calls} analyst queries with top-k chunks. "
            + (
                "Deterministic fixture synthesis in MOCK_MODE."
                if settings.mock_mode
                else "SubQ synthesis over retrieved chunks."
            )
        ),
    )

    economics = ContextEconomics(
        corpus_tokens=corpus_tokens,
        cached_tokens=full_run.cached_tokens,
        cache_hit_rate=round(full_cache_rate, 4),
        uncached_tokens=max(full_run.input_tokens - full_run.cached_tokens, 0),
        input_price_per_million=settings.input_price_per_million,
        cached_input_price_per_million=settings.cached_input_price_per_million,
        output_price_per_million=settings.output_price_per_million,
        full_context_cost_usd=full_cost,
        rag_cost_usd=rag_cost,
        cache_savings_usd=cache_savings,
        projected_monthly_runs=projected_runs,
        projected_monthly_savings_usd=round(
            max(rag_cost - full_cost, 0.0) * projected_runs, 2
        ),
    )

    deltas = EvalDeltas(
        recall=round(full_recall - rag_recall, 4),
        grounding=round(full_grounding - rag_grounding, 4),
        latency_ms=full_run.latency_ms - rag_run.latency_ms,
        cost_usd=round(full_cost - rag_cost, 8),
    )

    return EvalComparison(
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        generated_at=datetime.now(timezone.utc),
        mode="mock" if settings.mock_mode else "live",
        golden_cases=len(cases),
        results=[result_full, result_rag],
        deltas=deltas,
        context_economics=economics,
        summary=(
            f"SubQ full-context passed {full_passed}/{len(cases)} fully grounded cases "
            f"at {full_cache_rate:.0%} cache reuse; chunked RAG passed {rag_passed}/{len(cases)}. "
            "Recall counts golden issue codes surfaced; grounding measures required exact-quote "
            "sources present per surfaced issue."
        ),
    )
