import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.schemas import EvidencePayload


STOP_WORDS = {
    "the", "and", "for", "with", "from", "this", "that", "was", "were",
    "failed", "failure", "error", "test", "because", "after", "before",
    "http", "https", "returned", "request", "response"
}


@dataclass(slots=True)
class NormalizedEvidence:
    combined_text: str
    error_tokens: list[str]
    strongest_http_method: str | None
    strongest_http_status: int | None
    strongest_http_path: str | None
    strongest_http_host: str | None
    endpoint_signature: str | None
    evidence_summary: str


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9_.:-]+", text.lower())
    return sorted({t for t in tokens if len(t) > 2 and t not in STOP_WORDS})[:80]


def _normalize_path(path: str) -> str:
    segments = []
    for segment in path.split("/"):
        if not segment:
            continue
        if segment.isdigit() or re.fullmatch(r"[0-9a-fA-F-]{12,}", segment):
            segments.append("{id}")
        else:
            segments.append(segment)
    return "/" + "/".join(segments)


def normalize_evidence(evidence: EvidencePayload) -> NormalizedEvidence:
    log_text = "\n".join(evidence.logs)
    exception = evidence.exception or ""
    http_descriptions: list[str] = []
    strongest = None

    for call in evidence.http_calls:
        parsed = urlparse(call.url)
        path = parsed.path or "/"
        http_descriptions.append(f"{call.method.upper()} {parsed.netloc}{path} {call.status or ''}".strip())
        priority = 0
        if call.status is not None:
            if call.status >= 500:
                priority = 100 + call.status
            elif call.status >= 400:
                priority = 50 + call.status
        if strongest is None or priority > strongest[0]:
            strongest = (priority, call, parsed)

    combined = "\n".join([exception, log_text, *http_descriptions]).strip()
    tokens = _tokenize(combined)

    if strongest:
        _, call, parsed = strongest
        normalized_path = _normalize_path(parsed.path or "/")
        signature = f"{call.method.upper()} {parsed.netloc}{normalized_path}"
        status_suffix = f" returned {call.status}" if call.status is not None else ""
        summary = f"{call.method.upper()} {parsed.path or '/'}{status_suffix}"
        return NormalizedEvidence(
            combined_text=combined,
            error_tokens=tokens,
            strongest_http_method=call.method.upper(),
            strongest_http_status=call.status,
            strongest_http_path=parsed.path or "/",
            strongest_http_host=parsed.hostname,
            endpoint_signature=signature,
            evidence_summary=summary,
        )

    fallback = exception or (evidence.logs[0] if evidence.logs else "No structured evidence supplied")
    return NormalizedEvidence(
        combined_text=combined,
        error_tokens=tokens,
        strongest_http_method=None,
        strongest_http_status=None,
        strongest_http_path=None,
        strongest_http_host=None,
        endpoint_signature=None,
        evidence_summary=fallback[:500],
    )
