# LLD — Low-Level Design

## Core entities

### `failure_incidents`
One row per failed automated test occurrence.

Key fields:
- test identity: `test_name`, `suite`
- execution: `run_id`, `repo`, `branch`, `commit_sha`, `environment`
- raw evidence: JSONB
- tags: JSONB
- timestamps

### `failure_analyses`
Latest/individual analysis record for an incident.

Key fields:
- `category`
- `confidence`
- `probable_root_cause`
- `evidence_summary`
- `failed_dependency`
- `endpoint_signature`
- `historical_similarity`
- `previous_incidents`
- `recommended_owner`
- `reasoning`

### `component_owners`
Maps a normalized component key to an owning team.

## Analysis pipeline

```text
FailureCreate
  -> normalize(evidence)
  -> classify(features)
  -> infer_root_cause(features, classification)
  -> correlate(current_signature, historical analyses)
  -> resolve_owner(component)
  -> persist FailureAnalysis
```

## Classifier priority

The MVP rule ordering is deliberate:

1. 5xx / network dependency evidence -> `DEPENDENCY_FAILURE`
2. test-data markers / 404 on expected entity -> `TEST_DATA_FAILURE`
3. browser/driver/locator/timeout automation markers -> `TEST_AUTOMATION_FAILURE`
4. environment readiness/configuration markers -> `ENVIRONMENT_FAILURE`
5. assertion mismatch with no stronger infra signal -> `PRODUCT_DEFECT`
6. otherwise -> `UNKNOWN`

Ordering prevents a downstream 503 from being mislabeled as a generic assertion failure.

## Correlation algorithm

Weighted score:

- same category: 0.35
- same probable dependency: 0.30
- same endpoint signature: 0.20
- Jaccard overlap of error tokens: 0.15

The best match becomes `historical_similarity`; the count of matches above the configured threshold becomes `previous_incidents`.

For production semantic matching, replace or augment token overlap with embeddings while retaining the exact evidence signals.

## API design

All APIs are under `/api/v1`. Models are Pydantic contracts; DB models remain internal.

## Security extension points

- OIDC middleware
- RBAC by org/team
- evidence redaction
- payload limits
- signed artifact URLs
- audit log
- tenant/organization identifier
