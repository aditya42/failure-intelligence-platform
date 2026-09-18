# API

## POST `/api/v1/failures`

Creates a failure incident and immediately analyzes it.

Request:

```json
{
  "test_name": "Checkout - reserve inventory",
  "suite": "checkout-regression",
  "run_id": "gh-99881",
  "repo": "commerce-tests",
  "branch": "feature/checkout",
  "commit_sha": "a1b2c3d",
  "environment": "qa",
  "evidence": {
    "exception": "Inventory reservation failed",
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
  "tags": ["checkout", "inventory"]
}
```

Response includes:

```json
{
  "id": "...",
  "test_name": "Checkout - reserve inventory",
  "analysis": {
    "category": "DEPENDENCY_FAILURE",
    "probable_root_cause": "Inventory API",
    "evidence_summary": "GET /inventory/123 returned 503",
    "historical_similarity": 0.92,
    "previous_incidents": 23,
    "recommended_owner": "Inventory Platform"
  }
}
```

## GET `/api/v1/failures`

Query params:
- `category`
- `environment`
- `search`
- `limit` (1-200)

## GET `/api/v1/failures/{incident_id}`

Returns a single incident and its latest analysis.

## POST `/api/v1/failures/{incident_id}/reanalyze`

Runs the current classifier/correlation/RCA implementation again.

## GET `/api/v1/stats`

Dashboard counts:
- total incidents
- 24-hour incidents
- category distribution
- top root causes
- average confidence

## GET `/api/v1/owners`

Returns configured ownership mappings.
