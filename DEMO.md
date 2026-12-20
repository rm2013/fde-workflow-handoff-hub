# Demo Script — Anchor-Domain Workflow Delivery & Handoff Hub

**Length:** 10–12 minutes · **Mode:** fully offline (`MOCK_MODE=true`, no API key)

## Before you start

Start the backend and frontend (two terminals):

```bash
# Terminal 1
cd backend
source .venv/bin/activate
MOCK_MODE=true uvicorn app.main:app --reload --port 8000

# Terminal 2
cd frontend
npm run dev
```

Open **http://localhost:5173** (dashboard) and keep
**http://localhost:8000/docs** in a second tab for API questions.

The demo uses three workflow packets:

| Packet | Name |
| --- | --- |
| `WF-2041` | North Harbor Logistics Center · Lease & Facility Onboarding |
| `WF-2042` | Riverton Cold Storage · Life-Safety & SLA Readiness |
| `WF-2043` | Southline Cross-Dock · Platform Cutover |

---

## Act 1 — Multi-channel intake (1 min)

**Do:** Open the dashboard as **Domain Ops** (default). Point at the workflow queue on the left.

**Say:**
> "Four intake channels feed this queue: email, FTP, API and portal drops. Each drop is
> normalized into a workflow packet and permissioned by AD group. Eight synthetic documents
> span leases, SLAs, permits, work orders, IoT specs, onboarding checklists, an access matrix
> and a cutover runbook."

**Do:** Select **WF-2041 (North Harbor)**.

---

## Act 2 — Audit & confidence-gated HITL (2–3 min)

**Do:** Trigger the audit (or let it run on selection) and open a finding with a confidence
score below `0.80`.

**Say:**
> "A deterministic Python rules engine runs separately from SubQ's semantic cross-document
> reconciliation. Every finding carries a confidence score, exact citations and a route.
> At 0.80 or above it auto-approves; below that it lands in the human review queue.
> A Pydantic validator enforces the route contract at construction time, so a finding
> can't claim 'auto-approved' with a low score."

**Do:** Expand the citations on the HITL finding. Show the verbatim quote.

**Say:**
> "Citations must include doc ID, name, section and an exact verbatim quote. Both the mock
> corpus and the live parser reject quotes that don't literally appear in the named section,
> so there's no hallucinated evidence."

**Talking point:** The lease says X, the HVAC work order says Y, the IoT spec says Z —
the finding exists because the three documents disagree across sources.

---

## Act 3 — Role-scoped governance (2 min)

**Do:** Switch the role in the top bar: **Domain Ops → Central IT → Executive**.
Watch the documents and fields change.

**Say:**
> "RBAC is applied *after* reconciliation, not before. Inaccessible documents are removed,
> any finding that cites an inaccessible source is withheld entirely, and restricted fields
> are nulled with `redacted_fields` recorded.
> - **Domain Ops** sees lease/facility documents and the HITL queue, but no cost or platform internals.
> - **Central IT** sees platform and network specs, not commercial terms.
> - **Executive** sees cost fields and summaries, not platform internals."

**Do (optional):** Open Handoff as a restricted role and show the full-packet attestation gate.

---

## Act 4 — Evaluation: SubQ vs. chunked RAG (2 min)

**Do:** Click the **Evaluation** tab.

**Say:**
> "The same golden dataset runs through SubQ full-context reconciliation and a chunked RAG
> baseline. We compare recall, exact-quote grounding, latency and cost. Note the cache-hit
> economics: repeated document prefixes bill at the cached rate, which changes the cost
> story at production volume. Token prices are illustrative demo assumptions, not a quote."

**Do:** Point at one metric where full-context wins, e.g. a cross-document finding that
RAG misses because the evidence is split across chunks.

---

## Act 5 — Production handoff & export (2 min)

**Do:** Select **WF-2041** and click the **Handoff** tab.

**Say:**
> "Handoff is gated on four readiness areas: Eval, Observability, Security and Owner
> sign-off. Each gate lists explicit criteria for the Business Owner, Central IT and the FDE.
> Blocked gates can't be papered over."

**Do:** Review the owner model, then export **Markdown**, then **JSON**.

**Say:**
> "The exported blueprint is the artifact that moves this workflow from FDE delivery to
> production ownership."

---

## Act 6 — Packet variety (1 min, optional)

**Do:** Quickly click **WF-2042 (Riverton)** and **WF-2043 (Southline)**.

**Say:**
> "Riverton is a life-safety and SLA case: permit and cold-chain SLA conflicts.
> Southline is a platform cutover: access matrix and runbook, mostly Central IT territory."

---

## API-only fallback

If the UI isn't available, everything works through the API at `http://localhost:8000`:

```bash
# Health / mode / corpus counts
curl -s localhost:8000/api/health

# Role policy + delivery queue
curl -s "localhost:8000/api/bootstrap?role=domain_ops"

# Full audit with trace, findings and RBAC scope
curl -s -X POST localhost:8000/api/audit \
  -H 'Content-Type: application/json' \
  -d '{"workflow_id":"WF-2041","role":"domain_ops"}'

# Golden-dataset evaluation: SubQ vs RAG
curl -s -X POST localhost:8000/api/eval \
  -H 'Content-Type: application/json' \
  -d '{"workflow_id":"WF-2041"}'

# Handoff gates, and export as Markdown / JSON
curl -s "localhost:8000/api/handoff/WF-2041?role=domain_ops"
curl -s "localhost:8000/api/handoff/WF-2041/export?role=domain_ops&format=md" -o handoff.md
curl -s "localhost:8000/api/handoff/WF-2041/export?role=domain_ops&format=json" -o handoff.json
```

> Check exact request bodies in http://localhost:8000/docs if fields differ.

---

## Likely questions

- **"Is this real SubQ or canned?"** Default is mock (`MOCK_MODE=true`). Set `SUBQ_API_KEY`
  and `MOCK_MODE=false` in `backend/.env` for live calls; without a key the API returns a
  clear 503 rather than silently faking it.
- **"Why separate rules from the model?"** Deterministic guardrails are auditable and cheap;
  the model handles semantic cross-document reconciliation. The orchestrator labels and
  combines both.
- **"Can we run it fully offline?"** Yes, that is the default mode.
