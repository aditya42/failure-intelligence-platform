# Enterprise intelligence: milestones 3–10

## Run
```bash
cp .env.example .env
docker compose up -d --build
```
UI http://localhost:5173, API http://localhost:8000/docs. Existing deterministic
analysis stays available. PostgreSQL 17 with pgvector is required; back up old
volumes first and test the image upgrade (especially collation differences).
The schema changes are additive, not versioned Alembic migrations.

## AI
Set AI_BASE_URL, AI_API_KEY, EMBEDDING_MODEL (1536 dimensions, e.g.
text-embedding-3-small for an OpenAI-compatible provider), and RCA_MODEL
to a compatible chat model. Leave either model empty to disable that feature.
The AI button enriches a selected incident, stores vectors in pgvector and
retrieves up to five earlier incidents in the same environment/model. Cosine
scores are similarity measures, not probabilities. Only enriched incidents
are searchable. The optional single-instance worker backfills oldest incidents:
```bash
docker compose -f docker-compose.yml -f compose.ai.yml up -d --build
```
Do not scale the AI worker: it has no distributed lease. Provider errors
are recorded; use the button to retry. Provider inference happens outside
DB transactions. It sends minimized analysis text, not attachments; use
a trusted/private provider and review data policy before enabling it.
LLM claims must cite known evidence IDs; validation does not prove entailment.
AI output never changes the deterministic diagnosis or executes actions.

## Flakiness and feedback
The Playwright reporter submits every execution attempt, keyed by repo,
environment, run, test identity and retry. Flaky rate is observed runs with a
failure followed by a later pass divided by observed runs, not a statistical
prediction or proof of cause. Missing attempt telemetry biases results.
Feedback is append-only and references an analysis revision; accept, reject or
correct fields. Two or more distinct earlier, unanimous reviewed incidents
with the same repo/environment/category/endpoint may inform future owner routing.
No model retraining or category auto-override occurs.

## API
- POST /api/v1/executions; GET /api/v1/flakiness?days=30
- POST/GET /api/v1/failures/{id}/feedback
- POST/GET /api/v1/failures/{id}/enrich
- GET /api/v1/integrations; POST /api/v1/failures/{id}/deliver/{slack|jira|github}
- GET /api/v1/enterprise/stats; GET /metrics

Configure integration environment variables from .env.example. Admin explicitly
initiates each delivery; no external tickets are created automatically.
One delivery per incident/target; timeout or uncertain status requires manual
reconciliation rather than blind retry. Jira issue type is Bug, GitHub destination
is a configured repository, Slack uses a configured incoming webhook.

## Observability
```bash
docker compose -f docker-compose.yml -f compose.observability.yml up -d --build
```
Grafana http://localhost:3000 (admin / local-demo-only unless overridden);
Prometheus http://localhost:9090. Dashboard shows queue status, request rate,
and p95 API latency. OTLP collector logs trace spans. Datadog collector example
requires the contrib distribution and DD_API_KEY / DD_SITE; configure scrape auth
when AUTH_REQUIRED=true. Metrics are per API process except queue state from DB;
worker tracing and centralized log shipping remain future work.

## Security and deployment
Development defaults are unauthenticated. Never expose them publicly.
Set AUTH_REQUIRED=true, DEMO_SEED=false, four unique random keys of at least
24 characters, and strong DB credentials. Roles: ingest (submit only), viewer
(read), analyst (read/reanalyze/enrich/feedback), admin (all including delivery).
Use X-API-Key; UI session storage is a demo access mechanism, not SSO.
Redaction is best-effort: do not submit credentials, PII or raw artifacts.
Previously stored evidence is not retrospectively scrubbed. No per-user identity,
tenant isolation, rotation UI, audit-grade attribution, rate limiting, SSO,
or enterprise compliance certification. Use TLS, private network, secret manager,
network policies, backups and a restricted DB account in production.
Startup requires extension/DDL rights; preprovision vector and schema with an
administrative migration job for stricter environments.
Kubernetes example deploys backend, worker and frontend against an external
PostgreSQL+pgvector DB. Build frontend with VITE_API_URL="" for same-origin
NGINX proxy. Replace registry images, set fi-secrets and config, and provision
TLS ingress before applying. Not a managed cloud installation.

## Verification
CI includes original unit/build/queue checks and authenticated integration
smoke using a deterministic provider stub and real PostgreSQL/pgvector.
It tests vector storage and retrieval, citation validation, RBAC, redaction,
feedback learning, attempt deduplication, flakiness, mock Jira/Slack and metrics.
The stub is not a semantic-quality or live-provider evaluation. GitHub issues
and Datadog require real credentials and are not called by CI.
Manual benchmark workflow or local k6:
```bash
k6 run -e VUS=25 -e DURATION=30s scripts/load.js
```
This measures ingestion acknowledgement latency/error rate, not end-to-end
analysis throughput. Run only on disposable non-production infrastructure.
No enterprise capacity/SLA is claimed until measured.
