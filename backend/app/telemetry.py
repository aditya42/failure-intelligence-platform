"""Low-cardinality HTTP metrics and optional OTLP traces."""
import time
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, Gauge, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from sqlalchemy import select, func
from app.config import settings
from app.database import SessionLocal
from app.models import AnalysisJob

HTTP_REQUESTS = Counter("fi_http_requests_total", "HTTP responses", ["method", "route", "status"])
HTTP_LATENCY = Histogram("fi_http_request_seconds", "HTTP duration", ["method", "route"])
JOB_STATES = Gauge("fi_analysis_jobs", "Durable jobs by state", ["state"])

class TelemetryMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.monotonic()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = getattr(request.scope.get("route"), "path", "unmatched")
            HTTP_REQUESTS.labels(request.method, route, str(status)).inc()
            HTTP_LATENCY.labels(request.method, route).observe(time.monotonic() - start)

async def metrics_response():
    async with SessionLocal() as db:
        counts = dict((await db.execute(select(AnalysisJob.status, func.count()).group_by(AnalysisJob.status))).all())
    for state in ("queued", "completed", "failed"):
        JOB_STATES.labels(state).set(counts.get(state, 0))
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})

def setup_tracing(app):
    if not settings.otel_enabled:
        return
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider, excluded_urls="health,ready,metrics")
