# Automated Failure Intelligence Platform

A reference implementation for automated test-failure triage:

```text
Failed Test
    ↓
Evidence Collection
    ↓
Failure Classifier
    ↓
Historical Correlation
    ↓
Root Cause Analysis
    ↓
Owner Recommendation
```

Example result:

```text
Failure Category:
DEPENDENCY_FAILURE

Probable root cause:
Inventory API

Evidence:
GET /inventory/123 returned 503

Historical similarity:
92%

Previous incidents:
23

Recommended owner:
Inventory Platform
```

## What is included

- **Frontend:** React + TypeScript + Vite dashboard
- **Backend:** FastAPI REST API
- **Database:** PostgreSQL
- **Intelligence:** deterministic rule classifier, historical-similarity engine, RCA engine, owner routing
- **Extensibility:** provider-neutral interface points for future LLM/embedding enrichment
- **Operations:** Docker Compose, health endpoints, seed data, tests, GitHub Actions CI
- **Documentation:** PRD, HLD, LLD, data model, API examples
- **Integration example:** Playwright reporter that automatically submits failed tests

## Architecture

```text
Playwright / Selenium / API / Mobile / CI
                   |
                   v
          POST /api/v1/failures
                   |
                   v
            Evidence Normalizer
                   |
                   v
             Rule Classifier
                   |
                   v
         Historical Correlator
                   |
                   v
              RCA Engine
                   |
                   v
             Owner Resolver
                   |
          +--------+--------+
          |                 |
          v                 v
     PostgreSQL        React Dashboard
```

For a larger deployment, move `AnalysisPipeline.analyze()` behind Kafka/SQS/RabbitMQ and run stateless workers.

## Quick start

Prerequisites: Docker + Docker Compose.

```bash
cp .env.example .env
docker compose up --build
```

Open:

- UI: `http://localhost:5173`
- API: `http://localhost:8000`
- OpenAPI: `http://localhost:8000/docs`
- API health: `http://localhost:8000/health`

The backend automatically creates tables and inserts sample incidents on an empty database.

## Submit a failed test

```bash
curl -X POST http://localhost:8000/api/v1/failures \
  -H 'Content-Type: application/json' \
  -d '{
    "test_name": "Checkout - reserve inventory",
    "suite": "checkout-regression",
    "run_id": "gh-99881",
    "repo": "commerce-tests",
    "branch": "feature/checkout",
    "commit_sha": "a1b2c3d",
    "environment": "qa",
    "evidence": {
      "exception": "Checkout failed because inventory reservation was unavailable",
      "logs": ["reserveInventory failed after 3 attempts"],
      "http_calls": [
        {
          "method": "GET",
          "url": "https://inventory.internal/inventory/123",
          "status": 503,
          "duration_ms": 702
        }
      ]
    },
    "tags": ["checkout", "inventory", "critical"]
  }'
```

## Intelligence behavior

The initial skeleton deliberately uses explainable, deterministic logic:

1. **Evidence normalization** turns raw HTTP calls, logs, exception text and metadata into a consistent feature set.
2. **Classification** identifies dependency, environment, test-data, automation, product/assertion, or unknown failures.
3. **Historical correlation** compares category, dependency, endpoint signature and error-token overlap.
4. **Root-cause analysis** selects the strongest failure signal and explains why.
5. **Owner resolution** maps a component/dependency to an engineering team.

This gives you a stable baseline before adding ML/LLM behavior.

## Production evolution

Recommended next steps for an organization-wide platform:

- Replace synchronous analysis with an event bus and worker pool.
- Add SSO/OIDC and RBAC.
- Add CI adapters for GitHub Actions, Jenkins, Buildkite, GitLab and Azure DevOps.
- Add native artifact ingestion for Playwright traces/HAR, screenshots and logs.
- Add embeddings with `pgvector` or a vector store for semantic incident similarity.
- Add an LLM RCA provider behind a guarded interface; retain deterministic evidence and citations.
- Add ownership synchronization from CODEOWNERS/service catalog.
- Add Jira/ServiceNow incident linking.
- Add feedback labels: correct category, correct owner, accepted root cause.
- Track classifier precision/recall, mean triage time, auto-routing accuracy and recurrence rate.

## Project structure

```text
.
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── services/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── seed.py
│   │   └── main.py
│   └── tests/
├── frontend/
│   └── src/
├── docs/
├── integrations/playwright/
├── .github/workflows/
└── docker-compose.yml
```

## API endpoints

- `POST /api/v1/failures` — ingest + analyze a failed test
- `GET /api/v1/failures` — list/filter failures
- `GET /api/v1/failures/{id}` — incident detail
- `POST /api/v1/failures/{id}/reanalyze` — run the current analysis engine again
- `GET /api/v1/stats` — dashboard aggregates
- `GET /api/v1/owners` — component ownership map
- `GET /health` — liveness

See `docs/API.md` for request/response details.


## Durable analysis (milestone 2)

The original synchronous endpoint remains compatible. For CI ingestion use
`POST /api/v1/failure-jobs` with an `Idempotency-Key` header and the same
failure payload. It returns HTTP 202 and a job/incident ID. Poll
`GET /api/v1/failure-jobs/{id}` and read the incident once completed.

Docker Compose starts a separate PostgreSQL-backed worker; scale locally with
`docker compose up --build --scale worker=3`. Workers use row locks and
SKIP LOCKED; a successful analysis and completed job commit together.
Caught analysis failures retry up to three attempts; crashed transactions roll
back and become eligible again. Terminal failures are visible in the dashboard.
The new queue table is additive and created at startup, preserving existing rows.
Historical matching uses distinct earlier incidents in the same environment,
not analysis revisions. The count is bounded by the configured history limit.

See [milestone 2](docs/MILESTONE-2.md) for the smoke test and limitations.


## Enterprise intelligence (milestones 3–10)

See [Enterprise guide](docs/ENTERPRISE.md) for architecture, API contracts,
setup, security limitations, validation and deployment.

- pgvector semantic search with optional OpenAI-compatible embeddings (1536 dimensions)
- Evidence-cited LLM hypotheses, separate from deterministic RCA
- Retry-aware flaky test statistics and Playwright attempt ingestion
- Human feedback and conservative owner-learning consensus
- Explicit Jira, Slack and GitHub issue delivery with duplicate protection
- Prometheus/Grafana, optional OpenTelemetry and Datadog collector example
- Role API keys, best-effort evidence minimization, and opt-in AI/external delivery
- Kubernetes deployment template and k6 benchmark workflow

Local deterministic mode works without AI credentials. Enable models in .env to
use on-demand enrichment, or start the optional AI worker. Before upgrading an
existing database volume, back it up and verify compatibility with the new
pgvector image (same PostgreSQL major version). Do not delete existing volumes.

### CI stability decisions

POST /api/v1/stability/evaluate with repo, test_name, environment, owner, critical,
quarantined and runs. Supply one final result per CI run for the same test, branch and
environment in chronological order. Each run contains run_id, revision and outcome
(pass, fail, infra or skip). Send 1–100 runs. Duplicate IDs are rejected.

The policy examines up to 30 contiguous results on the newest revision. Infrastructure
errors and skips break the window. Quarantine requires at least ten samples, three
failures, four outcome changes and a failure in the latest five. Critical tests (default),
missing owners and failure rates above 50% require review when that pattern appears.
Three consecutive failures always trigger regression review. Ten clean runs allow reinstatement.

The response includes action, reason, sample_size, failure_rate, transitions and ordered
evidence IDs. CI owns the ledger and applies decisions. Keep running quarantined tests,
retain review evidence and keep release checks blocking on errors or review.
