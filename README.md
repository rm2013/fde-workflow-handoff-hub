# Anchor-Domain Workflow Delivery & Handoff Hub

A runnable full-stack FDE showcase for **Lease & Facility Onboarding Operations** in a global logistics real-estate company. It demonstrates the delivery lifecycle from multi-channel intake through SubQ reconciliation, confidence-gated human review and a production handoff blueprint.

The app runs fully offline with `MOCK_MODE=true` by default. No API key is required to start it.

## What the app demonstrates

- **Multi-channel intake & cataloging** — email, FTP, API and portal drops are normalized into AD-group-permissioned workflow packets. Eight synthetic documents span leases, SLAs, permits, work orders, IoT/network specs, onboarding checklists, an access matrix and a cutover runbook.
- **SubQ full-context reconciliation vs. chunked RAG** — the audit runs deterministic Python guardrails separately from semantic cross-document reconciliation. The evaluation compares recall, exact-quote grounding, latency and cost, including cache-hit economics.
- **Confidence-gated HITL** — every finding carries a confidence score, exact citations and a route. Confidence `>= 0.80` is auto-approved; anything below goes to the human review queue. A Pydantic validator enforces the route contract.
- **Role-scoped governance** — Domain Ops, Central IT / Platform and Executive Sponsor views expose different documents and sensitive fields. Restricted handoff views require an explicit full-packet attestation gate.
- **Production handoff** — gates for Eval, Observability, Security and Owner Sign-off, with explicit Business Owner / Central IT / FDE criteria and Markdown/JSON export.

## Stack

- **Backend:** Python 3.11+, FastAPI, Pydantic v2, httpx, pytest
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide React

## Quick start

### 1. Backend

```bash
cd fde-workflow-handoff-hub/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

### 2. Frontend

In a second terminal:

```bash
cd fde-workflow-handoff-hub/frontend
npm install
npm run dev
```

Dashboard: <http://localhost:5173>

The Vite dev server proxies `/api` to `http://localhost:8000`.

## Modes

Default mode needs no configuration:

```bash
MOCK_MODE=true
```

Live SubQ calls:

```bash
cd backend
cp .env.example .env
# set SUBQ_API_KEY and MOCK_MODE=false in .env
uvicorn app.main:app --reload --port 8000
```

`SUBQ_BASE_URL`, `SUBQ_MODEL`, timeout and token prices are configurable in `.env`. The token prices in `.env.example` are illustrative demo assumptions, not a commercial quote. If `MOCK_MODE=false` without a key, the API returns a clear 503 instead of silently falling back to mock data.

## Verification

```bash
# Backend contracts and smoke tests (MOCK_MODE=true)
cd fde-workflow-handoff-hub/backend
source .venv/bin/activate
pytest -q

# Frontend production build
cd ../frontend
npm run build
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Mode, model and corpus counts |
| GET | `/api/bootstrap?role=` | Role policy and delivery queue |
| POST | `/api/audit` | Full audit with trace, findings and RBAC scope |
| POST | `/api/eval` | Golden-dataset SubQ vs. RAG comparison |
| GET | `/api/handoff/{workflow_id}?role=` | Readiness gates and ownership model |
| GET | `/api/handoff/{workflow_id}/export?role=&format=md\|json` | Downloadable handoff blueprint |

## Demo flow

1. Open the dashboard as **Domain Ops** and inspect the North Harbor packet.
2. Expand citations on a HITL finding to see the verbatim lease / work-order evidence.
3. Switch to **Central IT** to expose platform documents and technical detail; switch to **Executive** to expose cost fields and hide platform internals.
4. Review the **Evaluation** tab: SubQ full-context vs. chunked RAG, plus cache economics.
5. Open **Handoff**, review the owner criteria and blocked gates, then export `.md` or `.json`.

## Data contracts

- `Finding.route` is validated against `confidence_score` at construction time.
- Citations require `doc_id`, `doc_name`, `section` and a verbatim `exact_quote`; the mock corpus and live parser both reject quotes that are not present in the named section.
- RBAC is applied after reconciliation: inaccessible documents are removed, findings with any inaccessible source are withheld, and restricted fields are nulled with `redacted_fields` recorded.
- Deterministic and semantic findings are labeled separately and combined by the orchestrator.

## Project layout

```text
backend/
  app/
    main.py
    config.py
    schemas.py
    corpus/          # loader + 8 synthetic documents
    engines/         # SubQ client, RAG baseline, rules, eval runner
    services/        # orchestrator, RBAC, handoff exporter
  tests/
frontend/
  src/
    App.tsx
    api.ts
    types.ts
    components/      # TopBar, WorkflowQueue, EvalScorecard, HandoffChecklist
```
