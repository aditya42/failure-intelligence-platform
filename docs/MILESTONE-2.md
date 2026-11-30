# Milestone 2: Durable ingestion and reliable correlation

## Design

CI reporter -> HTTP 202 -> PostgreSQL incident + analysis job (one transaction)
-> worker (FOR UPDATE SKIP LOCKED) -> deterministic RCA -> analysis + completed job (one transaction)
-> dashboard (polls every 10 seconds).

A PostgreSQL queue avoids introducing Kafka and dual-write complexity at this
stage. It is a modest-throughput worker architecture, not a benchmarked
enterprise deployment. Each worker holds a transaction during analysis; do
not add remote LLM calls inside it without introducing leases or an outbox.

## Try it

```bash
docker compose up --build -d
curl -f http://localhost:8000/ready
curl -fsS -X POST http://localhost:8000/api/v1/failure-jobs \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: demo-001' \
  -d '{"test_name":"Inventory reservation","suite":"checkout","repo":"demo","run_id":"run-1","environment":"qa","evidence":{"http_calls":[{"url":"https://inventory.internal/inventory/123","status":503}]}}'
```

Repeat the exact command: the returned job ID must stay the same. Change the
payload but not the key: expect 409. Poll the returned ID at
`GET /api/v1/failure-jobs/{id}`; inspect the incident via
`GET /api/v1/failures/{incident_id}`.

Stop the worker, submit a new key, observe queued state, restart the worker and
observe completion. The dashboard refreshes automatically. A bounded retry
handles analysis errors; a hard worker crash rolls back the entire transaction
and does not consume an attempt. Terminal failed jobs currently require manual
operator intervention; there is no replay endpoint.

## Remaining work

- Authentication/RBAC, evidence redaction and retention before public exposure.
- Alembic migrations and production bootstrapping.
- Semantic embeddings/pgvector and evidence-grounded optional LLM analysis.
- Flakiness requires collecting passing attempts as well as failures.
- Analyst feedback, Jira/Slack integration, performance and security testing.
- Historical count is based on a bounded sample of earlier incidents in the
  same environment, not the total lifetime incident count.
- The UI's list and routing metric cover the recent 100 incidents.
