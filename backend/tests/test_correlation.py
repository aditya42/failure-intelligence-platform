from app.services.correlation import CorrelationCandidate, similarity


def test_strong_same_failure_similarity():
    left = CorrelationCandidate(
        category="DEPENDENCY_FAILURE",
        probable_root_cause="Inventory API",
        endpoint_signature="GET inventory.internal/inventory/{id}",
        error_tokens=["inventory", "503", "unavailable"],
    )
    right = CorrelationCandidate(
        category="DEPENDENCY_FAILURE",
        probable_root_cause="Inventory API",
        endpoint_signature="GET inventory.internal/inventory/{id}",
        error_tokens=["inventory", "503", "service", "unavailable"],
    )
    assert similarity(left, right) > 0.9


def test_unrelated_failures_score_low():
    left = CorrelationCandidate(
        category="DEPENDENCY_FAILURE",
        probable_root_cause="Inventory API",
        endpoint_signature="GET inventory.internal/inventory/{id}",
        error_tokens=["inventory", "503"],
    )
    right = CorrelationCandidate(
        category="TEST_AUTOMATION_FAILURE",
        probable_root_cause="Automation Harness / Locator",
        endpoint_signature=None,
        error_tokens=["locator", "strict", "mode"],
    )
    assert similarity(left, right) < 0.2
