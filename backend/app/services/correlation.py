from dataclasses import dataclass
from typing import Iterable


@dataclass(slots=True)
class CorrelationCandidate:
    category: str
    probable_root_cause: str
    endpoint_signature: str | None
    error_tokens: list[str]


@dataclass(slots=True)
class CorrelationResult:
    best_similarity: float
    previous_incidents: int


def _jaccard(left: list[str], right: list[str]) -> float:
    a, b = set(left), set(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def similarity(current: CorrelationCandidate, historical: CorrelationCandidate) -> float:
    score = 0.0
    overlap = _jaccard(current.error_tokens, historical.error_tokens)
    same_endpoint = bool(current.endpoint_signature and current.endpoint_signature == historical.endpoint_signature)
    generic_roots = {"undetermined", "application behavior", "downstream dependency", "test data / fixture", "automation harness / locator", "test environment"}
    if current.category == historical.category:
        score += 0.35
    if (
        current.probable_root_cause
        and historical.probable_root_cause
        and current.probable_root_cause.lower() == historical.probable_root_cause.lower()
        and (current.probable_root_cause.lower() not in generic_roots or overlap >= 0.5 or same_endpoint)
    ):
        score += 0.30
    if (
        current.endpoint_signature
        and historical.endpoint_signature
        and current.endpoint_signature == historical.endpoint_signature
    ):
        score += 0.20
    score += 0.15 * overlap
    return min(score, 1.0)


def correlate(
    current: CorrelationCandidate,
    history: Iterable[CorrelationCandidate],
    threshold: float = 0.60,
) -> CorrelationResult:
    scores = [similarity(current, item) for item in history]
    if not scores:
        return CorrelationResult(0.0, 0)
    return CorrelationResult(
        best_similarity=max(scores),
        previous_incidents=sum(1 for score in scores if score >= threshold),
    )
