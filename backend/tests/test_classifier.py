from app.schemas import EvidencePayload
from app.services.classifier import classify
from app.services.normalizer import normalize_evidence


def test_dependency_5xx_classification():
    evidence = EvidencePayload.model_validate({
        "http_calls": [{"method": "GET", "url": "https://inventory.internal/inventory/123", "status": 503}]
    })
    result = classify(normalize_evidence(evidence))
    assert result.category == "DEPENDENCY_FAILURE"
    assert result.confidence >= 0.9


def test_locator_classification():
    evidence = EvidencePayload(exception="locator.click: strict mode violation")
    result = classify(normalize_evidence(evidence))
    assert result.category == "TEST_AUTOMATION_FAILURE"


def test_test_data_classification():
    evidence = EvidencePayload(exception="Product not found for test data")
    result = classify(normalize_evidence(evidence))
    assert result.category == "TEST_DATA_FAILURE"
