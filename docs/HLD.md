# HLD — High-Level Design

## Logical architecture

```text
Test Frameworks / CI
        |
        | failure event
        v
+--------------------+
| Failure Ingest API |
+---------+----------+
          |
          v
+--------------------+
| Evidence Normalizer|
+---------+----------+
          |
          v
+--------------------+
| Failure Classifier |
+---------+----------+
          |
          v
+----------------------+
| Historical Correlator|
+----------+-----------+
           |
           v
+--------------------+
| RCA + Owner Engine |
+---------+----------+
          |
          +------------------+
          |                  |
          v                  v
   +-------------+      +-----------+
   | PostgreSQL  |      | Dashboard |
   +-------------+      +-----------+
```

## Components

### Ingest API
Receives test metadata and evidence from any test framework. The contract is intentionally framework-agnostic.

### Evidence normalizer
Extracts endpoint signatures, status codes, exception tokens and service candidates.

### Failure classifier
MVP uses deterministic rules so every category is explainable. A future ML/LLM classifier can implement the same interface.

### Historical correlator
Computes a similarity score against recent historical incidents using weighted signals:
- category
- probable dependency/root cause
- endpoint signature
- normalized error tokens

### RCA engine
Uses strongest evidence to form a probable root cause. It does not treat a model guess as evidence.

### Owner resolver
Maps component identifiers to owners. In production this can synchronize with CODEOWNERS, Backstage, OpsLevel, ServiceNow CMDB, etc.

### UI
Shows organization-wide failure distribution, recent incidents and detailed RCA/correlation evidence.

## Scale-out design

For high event volume:

```text
CI -> Ingest API -> Event Bus -> Analysis Workers -> PostgreSQL
                         |              |
                         |              +-> Embedding/LLM provider
                         +-> object store for trace/HAR/screenshots
```

Keep large binary artifacts in object storage and store only references plus extracted features in PostgreSQL.

## Availability

- Run multiple stateless backend replicas behind a load balancer.
- PostgreSQL: managed HA with multi-AZ/failover.
- Event bus: replicated partitions/queues.
- UI: static assets on CDN.
- Cache dashboard aggregates in Redis only when needed.
