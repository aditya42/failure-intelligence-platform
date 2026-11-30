# Playwright integration

Copy `failure-intelligence-reporter.ts` into your Playwright repository, then register it in `playwright.config.ts`:

```ts
reporter: [
  ['line'],
  ['./reporters/failure-intelligence-reporter.ts']
]
```

Environment variables:

```bash
FAILURE_INTELLIGENCE_API_URL=http://failure-intelligence.internal
TEST_ENV=qa
```

On every non-passing, non-skipped test, the reporter sends the test identity, CI metadata, exception, stderr and artifact references to the platform. Extend the `httpCalls` section using your existing HAR/network-capture fixture so dependency 4xx/5xx responses become first-class RCA evidence.

For production, upload trace/HAR/screenshots to artifact/object storage and send URLs rather than raw binary data.


The milestone-2 reporter submits to the durable `/api/v1/failure-jobs`
endpoint and waits for pending submissions in `onEnd`. A key derived from the
run, GitHub run attempt, test ID and retry makes repeated delivery idempotent
for the same payload. Start the worker with Docker Compose. Network capture
still requires a framework-specific adapter; trace paths are local references.


## Enterprise reporting
Every attempt, including passed/skipped attempts, is now submitted to
`POST /api/v1/executions`. Flakiness is measured from failed attempts followed
by a passing retry within the same run. Set `FAILURE_INTELLIGENCE_API_KEY` to
the ingest-role key when authentication is enabled. Existing test runs do not
fail when the intelligence service is unavailable; watch reporter warnings.
