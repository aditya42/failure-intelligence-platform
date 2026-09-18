# PRD — Automated Failure Intelligence Platform

## Problem

Large engineering organizations lose significant time manually answering the same questions after automated tests fail:

- Is the failure caused by the product, test code, test data, environment, or a dependency?
- Has the same failure happened before?
- What evidence supports the conclusion?
- Which team should investigate it?
- Is the failure recurring or newly introduced?

At hundreds of engineers and thousands of tests, manual triage does not scale.

## Product goal

Convert raw automated-test failures into an explainable incident record containing:

- failure category
- probable root cause
- strongest evidence
- historical similarity
- previous incident count
- recommended owner
- confidence
- analysis explanation

## Users

- SDET / QE
- developers
- service owners
- CI/platform engineers
- engineering managers
- incident responders

## MVP functional requirements

1. Ingest failed-test metadata and evidence through a REST API.
2. Persist failures, normalized evidence, analysis results and ownership mappings.
3. Classify failures into a controlled taxonomy.
4. Correlate a new failure against historical incidents.
5. Produce a probable root cause with explainable evidence.
6. Recommend an owner.
7. Expose dashboard metrics and incident details.
8. Allow re-analysis after classifier logic changes.
9. Seed a local environment with representative sample data.

## Failure taxonomy

- `DEPENDENCY_FAILURE`
- `ENVIRONMENT_FAILURE`
- `TEST_DATA_FAILURE`
- `TEST_AUTOMATION_FAILURE`
- `PRODUCT_DEFECT`
- `UNKNOWN`

## Non-functional requirements

- Stateless API tier; horizontally scalable.
- PostgreSQL as durable system of record.
- Idempotency-ready ingestion model (`run_id` + test metadata).
- Analysis must remain explainable.
- P95 read APIs target <500 ms at normal dashboard load.
- Support eventual asynchronous analysis for high-volume deployments.
- No model vendor lock-in.
- Sensitive tokens/secrets must never be intentionally stored as evidence.

## Success metrics

- Mean time to triage
- % failures auto-classified
- classifier precision / recall
- owner-routing accuracy
- % incidents matched to prior failures
- false-positive correlation rate
- repeated failure rate
- mean time to resolution
- analyst override rate
