import { createHash } from 'node:crypto';
import type { FullConfig, Reporter, TestCase, TestResult } from '@playwright/test';

type HttpCall = {
  method: string;
  url: string;
  status?: number;
  duration_ms?: number;
};

export default class FailureIntelligenceReporter implements Reporter {
  private apiUrl = process.env.FAILURE_INTELLIGENCE_API_URL ?? 'http://localhost:8000';
  private repo = process.env.GITHUB_REPOSITORY ?? process.env.REPOSITORY_NAME ?? 'unknown';
  private runId = process.env.GITHUB_RUN_ID ?? process.env.BUILD_ID ?? `local-${Date.now()}`;
  private branch = process.env.GITHUB_HEAD_REF ?? process.env.GITHUB_REF_NAME ?? 'local';
  private commit = process.env.GITHUB_SHA ?? 'unknown';
  private environment = process.env.TEST_ENV ?? 'qa';

  onBegin(_config: FullConfig) {
    // Reporter intentionally has no global mutable test state.
  }

  private pending: Promise<void>[] = [];

  onTestEnd(test: TestCase, result: TestResult) {
    this.pending.push(this.publishAttempt(test, result));
    if (result.status === 'passed' || result.status === 'skipped') return;
    this.pending.push(this.publish(test, result));
  }

  async onEnd() {
    await Promise.allSettled(this.pending);
  }

  private headers(): Record<string,string> {
    const key = process.env.FAILURE_INTELLIGENCE_API_KEY;
    return {'content-type':'application/json', ...(key ? {'X-API-Key':key} : {})};
  }

  private async publishAttempt(test: TestCase, result: TestResult) {
    try {
      const response = await fetch(`${this.apiUrl}/api/v1/executions`, {
        method:'POST', headers:this.headers(), signal:AbortSignal.timeout(10000),
        body:JSON.stringify({repo:this.repo, environment:this.environment,
          run_id:this.runId+'-'+(process.env.GITHUB_RUN_ATTEMPT ?? '1'), test_key:test.id,
          test_name:test.title, retry:result.retry, status:result.status})
      });
      if(!response.ok) console.warn('[failure-intelligence] attempt ingest failed', response.status);
    } catch {console.warn('[failure-intelligence] attempt ingest unavailable');}
  }

  private async publish(test: TestCase, result: TestResult) {
    if (result.status === 'passed' || result.status === 'skipped') return;

    const attachments = result.attachments ?? [];
    const trace = attachments.find((item) => item.name === 'trace');
    const screenshot = attachments.find((item) => item.contentType?.startsWith('image/'));

    const httpCalls: HttpCall[] = [];
    // If your framework already captures HAR/network telemetry, transform it here
    // and populate httpCalls. Keep large HAR/trace files in artifact/object storage.

    const payload = {
      test_name: test.title,
      suite: test.parent.title || test.location.file,
      run_id: this.runId,
      repo: this.repo,
      branch: this.branch,
      commit_sha: this.commit,
      environment: this.environment,
      evidence: {
        exception: result.error?.message ?? result.errors?.map((e) => e.message).join('\n'),
        logs: result.stderr.map((item) => item.toString()).slice(-20),
        http_calls: httpCalls,
        screenshot_url: screenshot?.path ?? null,
        trace_url: trace?.path ?? null,
        extra: {
          retry: result.retry,
          duration_ms: result.duration,
          project: test.parent.project()?.name ?? null,
          file: test.location.file,
          line: test.location.line,
        },
      },
      tags: test.tags?.map((tag) => tag.replace(/^@/, '')) ?? [],
    };

    try {
      const key = createHash('sha256').update(JSON.stringify([this.runId, process.env.GITHUB_RUN_ATTEMPT ?? '1', test.id, result.retry])).digest('hex');
      const response = await fetch(`${this.apiUrl}/api/v1/failure-jobs`, {
        method: 'POST',
        headers: { ...this.headers(), 'Idempotency-Key': key },
        signal: AbortSignal.timeout(10000),
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        console.warn(`[failure-intelligence] ingest failed: ${response.status}`);
      }
    } catch (error) {
      // Failure intelligence must never fail the test run itself.
      console.warn('[failure-intelligence] ingest unavailable', error);
    }
  }
}
