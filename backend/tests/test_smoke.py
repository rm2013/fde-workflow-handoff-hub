"""Smoke and contract tests for the mock-mode showcase."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.corpus.loader import get_workflow, list_workflows
from app.main import app
from app.schemas import (
    Citation,
    Finding,
    FindingKind,
    FindingRoute,
    Severity,
)

client = TestClient(app)
ROLES = ("domain_ops", "central_it", "executive")


def _audit(workflow_id: str, role: str):
    response = client.post(
        "/api/audit", json={"workflow_id": workflow_id, "role": role}
    )
    assert response.status_code == 200, response.text
    return response.json()


def _assert_citations_exist(payload: dict) -> None:
    workflow = get_workflow(payload["workflow"]["id"])
    assert workflow is not None
    documents = {document.id: document for document in workflow.documents}
    for finding in payload["workflow"]["findings"]:
        for citation in finding["citations"]:
            document = documents[citation["doc_id"]]
            section = next(
                item
                for item in document.sections
                if item.heading == citation["section"]
            )
            assert citation["exact_quote"] in section.body


def test_health_and_corpus_shape():
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["mode"] == "mock"
    assert payload["workflows"] == 3
    assert payload["documents"] == 8

    workflows = list_workflows()
    doc_types = {
        document.doc_type
        for workflow in workflows
        for document in workflow.documents
    }
    assert {
        "lease",
        "sla",
        "permit",
        "work_order",
        "iot_spec",
        "onboarding_checklist",
        "access_matrix",
        "cutover_runbook",
    } <= doc_types


def test_bootstrap_is_role_policy_aware():
    policies = {}
    for role in ROLES:
        response = client.get("/api/bootstrap", params={"role": role})
        assert response.status_code == 200
        payload = response.json()
        assert payload["mode"] == "mock"
        assert len(payload["workflows"]) == 3
        assert sum(item["docs_total"] for item in payload["workflows"]) == 8
        policies[role] = payload["role_policy"]["ad_group"]
    assert len(set(policies.values())) == 3


def test_audit_contracts_and_role_scoping():
    payloads = {role: _audit("WF-2041", role) for role in ROLES}
    for role, payload in payloads.items():
        assert payload["mode"] == "mock"
        assert payload["role"] == role
        assert payload["summary"]["confidence_threshold"] == 0.80
        assert len(payload["trace"]) == 6
        assert payload["finding_access"]["total"] == 6
        _assert_citations_exist(payload)
        for finding in payload["workflow"]["findings"]:
            if finding["confidence_score"] >= 0.80:
                assert finding["route"] == "auto_approved"
            else:
                assert finding["route"] == "hitl_queue"

    domain = payloads["domain_ops"]
    central = payloads["central_it"]
    executive = payloads["executive"]

    assert domain["document_access"] == {"visible": 3, "total": 4}
    assert central["document_access"] == {"visible": 3, "total": 4}
    assert executive["document_access"] == {"visible": 2, "total": 4}

    domain_docs = {doc["id"] for doc in domain["workflow"]["documents"]}
    central_docs = {doc["id"] for doc in central["workflow"]["documents"]}
    executive_docs = {doc["id"] for doc in executive["workflow"]["documents"]}
    assert "nh-lease" in domain_docs and "nh-iot" not in domain_docs
    assert "nh-iot" in central_docs and "nh-lease" not in central_docs
    assert "nh-lease" in executive_docs and "nh-iot" not in executive_docs

    assert {"cost_impact_usd", "technical_detail"} <= set(domain["redactions"])
    assert "cost_impact_usd" in central["redactions"]
    assert executive["redactions"] == []

    assert all(
        finding["cost_impact_usd"] is None
        and finding["technical_detail"] is None
        for finding in domain["workflow"]["findings"]
    )
    assert any(
        finding["technical_detail"] for finding in central["workflow"]["findings"]
    )
    assert all(finding["cost_impact_usd"] is None for finding in central["workflow"]["findings"])
    executive_cold_chain = _audit("WF-2042", "executive")
    assert any(
        finding["cost_impact_usd"]
        for finding in executive_cold_chain["workflow"]["findings"]
    )
    assert all(
        finding["technical_detail"] is None for finding in executive["workflow"]["findings"]
    )

    kinds = {finding["kind"] for finding in domain["workflow"]["findings"]}
    assert kinds == {"deterministic", "semantic"}
    assert domain["summary"]["hitl_queue"] >= 1


def test_finding_route_contract_rejects_inconsistent_payload():
    with pytest.raises(ValidationError):
        Finding(
            id="bad-1",
            code="BAD-ROUTE",
            title="Invalid route",
            detail="Confidence below threshold cannot be auto-approved.",
            kind=FindingKind.semantic,
            severity=Severity.medium,
            confidence_score=0.42,
            citations=[
                Citation(
                    doc_id="nh-lease",
                    doc_name="North Harbor Master Lease",
                    section="Notices",
                    exact_quote="Formal notices must be sent to lease-admin@harborpoint.example and facilities@meridianfreight.example.",
                )
            ],
            route=FindingRoute.auto_approved,
            recommended_action="Route to HITL.",
            reviewer_group="Anchor Domain Ops",
        )


def test_eval_compares_full_context_against_chunked_rag():
    response = client.post("/api/eval", json={"workflow_id": "WF-2041"})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["golden_cases"] == 3
    assert len(payload["results"]) == 2
    by_engine = {result["engine"]: result for result in payload["results"]}
    full = by_engine["subq_full_context"]
    rag = by_engine["chunked_rag"]

    for result in (full, rag):
        assert 0.0 <= result["recall"] <= 1.0
        assert 0.0 <= result["grounding"] <= 1.0
        assert result["latency_ms"] >= 0
        assert result["cost_usd"] > 0
        assert result["cases_total"] == 3

    assert full["grounding"] > rag["grounding"]
    assert full["cases_passed"] > rag["cases_passed"]
    assert full["cache_hit_rate"] > rag["cache_hit_rate"]
    assert full["cost_usd"] < rag["cost_usd"]
    assert payload["context_economics"]["cache_hit_rate"] > 0.5
    assert payload["context_economics"]["cache_savings_usd"] > 0


def test_handoff_blueprint_and_exports():
    client.post("/api/eval", json={"workflow_id": "WF-2041"})
    response = client.get(
        "/api/handoff/WF-2041", params={"role": "executive"}
    )
    assert response.status_code == 200, response.text
    blueprint = response.json()
    assert blueprint["role"] == "executive"
    assert 0.0 <= blueprint["readiness_score"] <= 1.0
    assert blueprint["status"] in {"ready", "conditional", "blocked"}
    assert {gate["category"] for gate in blueprint["gates"]} == {
        "Eval",
        "Observability",
        "Security",
        "Owner Sign-off",
    }
    assert blueprint["ownership"]["handoff_criteria"]["business_owner"]
    assert blueprint["ownership"]["handoff_criteria"]["central_it"]
    assert blueprint["ownership"]["handoff_criteria"]["fde"]
    assert blueprint["eval_evidence"]

    markdown = client.get(
        "/api/handoff/WF-2041/export",
        params={"role": "executive", "format": "md"},
    )
    assert markdown.status_code == 200
    assert "Production Handoff Blueprint" in markdown.text
    assert "WF-2041" in markdown.text
    assert "text/markdown" in markdown.headers["content-type"]

    exported_json = client.get(
        "/api/handoff/WF-2041/export",
        params={"role": "executive", "format": "json"},
    )
    assert exported_json.status_code == 200
    parsed = json.loads(exported_json.text)
    assert parsed["workflow_id"] == "WF-2041"
    assert parsed["gates"]


def test_unknown_workflow_returns_404():
    assert client.post(
        "/api/audit", json={"workflow_id": "WF-NOPE", "role": "domain_ops"}
    ).status_code == 404
    assert client.post("/api/eval", json={"workflow_id": "WF-NOPE"}).status_code == 404
    assert client.get("/api/handoff/WF-NOPE").status_code == 404
