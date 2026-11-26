# Banking Agent Lab

> **Simulation notice:** The bank, customers, accounts, cards, transactions and all records are synthetic. No real customer data, funds, payment rails or banking services are used.

## Architecture
```mermaid
flowchart TD
 UI[Angular chat and review UI] --> AG[Python agent orchestrator]
 AG --> A[Account Agent]
 AG --> P[Payment Information Agent]
 AG --> F[Fraud Suspicion Agent]
 A --> API[Spring Boot API]
 P --> API
 F --> API
 API --> DB[(PostgreSQL + Flyway)]
 AG --> G[Input/output guardrails]
 F --> H[Human approval before card block]
 CI[GitHub Actions] --> API
 CI --> AG
 CI --> UI
```
`core/` is Java 21 / Spring Boot 3 with PostgreSQL, Flyway, and OpenAPI. `agents/` contains account, payment-information, and fraud-specialist agents behind deterministic triage handoffs, Spring API tool adapters, guardrails, and a 40-case evaluation. The default mock model needs no API key. `ui/` is an Angular chat, transaction view, and human fraud-review queue. Card blocking only follows an explicit human approval request to the core API. `docs/` contains user stories and traceability.

## Verify
GitHub Actions provisions PostgreSQL as a service and runs Maven with JaCoCo, pytest with a Python coverage gate, the mock-model evaluation, and an Angular production build. No local Docker or API key is required.
- Core: set `DATABASE_URL`, `DATABASE_USER`, and `DATABASE_PASSWORD`, then run `cd core && mvn -B verify`.
- Agents: `cd agents && pip install -r requirements.txt && pytest && python -m eval.run_eval`. Run the optional HTTP service with `uvicorn banking_agents.service:app --port 8000`; set `BANKING_CORE_URL=http://localhost:8080` to use Spring data instead of deterministic offline fixtures.
- UI: `cd ui && npm install && npm run build`; serve the Angular app on port 4200. It connects to the core API on port 8080 and agent service on port 8000.

## Results

Measured from the successful [GitHub Actions run](https://github.com/hamza2829/banking-agent-lab/actions/runs/45823468593):

| Measure | Result |
|---|---|
| Spring Boot core tests | 24 passed |
| Python agent tests | 126 passed |
| Total automated tests | 150 passed |
| Core line coverage (JaCoCo) | 100% (17/17 lines) |
| Python line coverage | 97.59% (162/166 lines) |
| Mock-model tool-choice accuracy | 1.000 (40 conversations) |
| Planted fraud flags returned for review | 30/30 |
| Guardrail blocks | 10/10 attack-style inputs |
| Angular production build | Passed |

The fraud count is the number of planted flags returned by the review-queue tool, not an independent model detection claim.

## Honest limitations
This is a **simulated bank**, uses a deterministic **mock model** by default, contains **no real customer data**, and is **not a real banking system**. The OpenAI Agents SDK is included; `agents/banking_agents/sdk_integration.py` documents the opt-in model-backed integration point. Card blocking requires explicit human approval. This is not financial, legal, compliance or security advice.
