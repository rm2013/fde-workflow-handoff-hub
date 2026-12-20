"""FastAPI server for the Anchor-Domain Workflow Delivery & Handoff Hub."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, NoReturn

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.config import settings
from app.corpus.loader import (
    ANCHOR_DOMAIN,
    get_workflow,
    list_workflows,
    total_documents,
)
from app.engines.eval_runner import run_evaluation
from app.engines.subq_client import (
    SubQClient,
    SubQResponseError,
    SubQUnavailable,
)
from app.schemas import (
    AuditRequest,
    AuditResponse,
    BootstrapResponse,
    EvalComparison,
    EvalRequest,
    HandoffBlueprint,
    HealthResponse,
    Role,
    WorkflowSummary,
)
from app.services.handoff_exporter import (
    build_handoff,
    handoff_to_json,
    handoff_to_markdown,
)
from app.services.orchestrator import run_audit
from app.services.rbac_filter import get_role_policy

app = FastAPI(
    title="Anchor-Domain Workflow Delivery & Handoff Hub",
    version="1.0.0",
    description=(
        "Multi-channel logistics/lease intake, SubQ full-context reconciliation, "
        "confidence-gated HITL routing and production handoff readiness."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

subq = SubQClient(settings)
_AUDIT_CACHE: dict[tuple[str, Role], AuditResponse] = {}
_EVAL_CACHE: dict[str, EvalComparison] = {}


def _workflow_or_404(workflow_id: str):
    workflow = get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} was not found")
    return workflow


def _raise_subq_http(exc: Exception) -> NoReturn:
    if isinstance(exc, SubQUnavailable):
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if isinstance(exc, SubQResponseError):
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    raise exc


async def _cached_audit(workflow_id: str, role: Role) -> AuditResponse:
    key = (workflow_id, role)
    if key in _AUDIT_CACHE:
        return _AUDIT_CACHE[key]
    workflow = _workflow_or_404(workflow_id)
    try:
        audit = await run_audit(workflow, role, subq, settings)
    except (SubQUnavailable, SubQResponseError) as exc:
        _raise_subq_http(exc)
    _AUDIT_CACHE[key] = audit
    return audit


async def _handoff(workflow_id: str, role: Role) -> HandoffBlueprint:
    workflow = _workflow_or_404(workflow_id)
    audit = await _cached_audit(workflow_id, role)
    return build_handoff(workflow, audit, _EVAL_CACHE.get(workflow_id), role)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "Anchor-Domain Workflow Delivery & Handoff Hub",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        mode=settings.mode,
        subq_configured=settings.subq_configured,
        subq_model=settings.subq_model,
        workflows=len(list_workflows()),
        documents=total_documents(),
    )


@app.get("/api/bootstrap", response_model=BootstrapResponse)
async def bootstrap(role: Role = Query(default=Role.domain_ops)) -> BootstrapResponse:
    summaries = []
    for workflow in list_workflows():
        summaries.append(
            WorkflowSummary(
                id=workflow.id,
                name=workflow.name,
                site=workflow.site,
                status=workflow.status,
                priority=workflow.priority,
                sla_due=workflow.sla_due,
                docs_total=len(workflow.documents),
                docs_visible=sum(
                    1 for document in workflow.documents if role in document.allowed_roles
                ),
                owner_business=workflow.owner_business,
            )
        )
    return BootstrapResponse(
        anchor_domain=ANCHOR_DOMAIN,
        generated_at=datetime.now(timezone.utc),
        mode=settings.mode,
        subq_configured=settings.subq_configured,
        role=role,
        role_policy=get_role_policy(role),
        workflows=summaries,
    )


@app.post("/api/audit", response_model=AuditResponse)
async def audit(request: AuditRequest) -> AuditResponse:
    workflow = _workflow_or_404(request.workflow_id)
    try:
        result = await run_audit(workflow, request.role, subq, settings)
    except (SubQUnavailable, SubQResponseError) as exc:
        _raise_subq_http(exc)
    _AUDIT_CACHE[(request.workflow_id, request.role)] = result
    return result


@app.post("/api/eval", response_model=EvalComparison)
async def evaluate(request: EvalRequest) -> EvalComparison:
    workflow = _workflow_or_404(request.workflow_id)
    try:
        comparison = await run_evaluation(workflow, subq, settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (SubQUnavailable, SubQResponseError) as exc:
        _raise_subq_http(exc)
    _EVAL_CACHE[request.workflow_id] = comparison
    return comparison


@app.get("/api/handoff/{workflow_id}", response_model=HandoffBlueprint)
async def handoff(
    workflow_id: str,
    role: Role = Query(default=Role.domain_ops),
) -> HandoffBlueprint:
    return await _handoff(workflow_id, role)


@app.get("/api/handoff/{workflow_id}/export")
async def export_handoff(
    workflow_id: str,
    role: Role = Query(default=Role.domain_ops),
    format: Literal["md", "json"] = Query(default="md"),
) -> Response:
    blueprint = await _handoff(workflow_id, role)
    if format == "json":
        content = handoff_to_json(blueprint)
        media_type = "application/json"
        suffix = "json"
    else:
        content = handoff_to_markdown(blueprint)
        media_type = "text/markdown"
        suffix = "md"
    filename = f"{workflow_id}-handoff-{role.value}.{suffix}"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
