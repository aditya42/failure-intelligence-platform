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
