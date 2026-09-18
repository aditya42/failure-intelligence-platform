from dataclasses import dataclass

from app.services.normalizer import NormalizedEvidence


@dataclass(slots=True)
class Classification:
    category: str
    confidence: float
    explanation: str


def classify(features: NormalizedEvidence) -> Classification:
    text = features.combined_text.lower()
    status = features.strongest_http_status

    if status is not None and status >= 500:
        return Classification(
            "DEPENDENCY_FAILURE",
            0.96,
            f"Downstream HTTP response returned server error {status}.",
        )

    network_markers = ("connection refused", "connection reset", "dns", "socket", "gateway timeout", "service unavailable")
    if any(marker in text for marker in network_markers):
        return Classification(
            "DEPENDENCY_FAILURE",
            0.90,
            "Network/dependency availability marker found in evidence.",
        )

    test_data_markers = (
        "test data", "account not found", "user not found", "product not found",
        "missing fixture", "invalid fixture", "data unavailable", "no eligible product"
    )
    if any(marker in text for marker in test_data_markers) or status == 404:
        return Classification(
            "TEST_DATA_FAILURE",
            0.86,
            "Evidence indicates missing or invalid test data.",
        )

    automation_markers = (
        "locator", "strict mode violation", "element not attached", "staleelement",
        "webdriver", "browser closed", "target page", "timeout waiting",
        "waiting for selector", "playwright"
    )
    if any(marker in text for marker in automation_markers):
        return Classification(
            "TEST_AUTOMATION_FAILURE",
            0.84,
            "Evidence contains browser/locator/test-harness failure markers.",
        )

    environment_markers = (
        "environment unavailable", "maintenance", "readiness failed",
        "configuration missing", "certificate", "proxy", "deployment unavailable"
    )
    if any(marker in text for marker in environment_markers):
        return Classification(
            "ENVIRONMENT_FAILURE",
            0.82,
            "Environment/configuration availability marker found.",
        )

    assertion_markers = ("assert", "expected", "actual", "mismatch", "should be", "unexpected value")
    if any(marker in text for marker in assertion_markers):
        return Classification(
            "PRODUCT_DEFECT",
            0.68,
            "Functional assertion failed without a stronger infrastructure signal.",
        )

    return Classification(
        "UNKNOWN",
        0.35,
        "Evidence does not match a high-confidence deterministic rule.",
    )
