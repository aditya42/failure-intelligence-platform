import pytest
from app.schemas import FailureCreate
from app.security import permitted, redact_evidence, redact_text
from app.services.ai import validate_vector, validate_rca
from app.services.feedback import consensus


def test_vector_validation():
    assert validate_vector([1.0] + [0.0] * 1535).startswith("[1.0,")
    for invalid in ([1.0], [0.0] * 1536, [float("nan")] * 1536):
        with pytest.raises(ValueError):
            validate_vector(invalid)


def test_evidence_citations_are_required():
    result = validate_rca({"claims": [{"hypothesis": "Possible dependency outage", "evidence_ids": ["E1"]}]}, {"E1"})
    assert result["verification_required"]
    with pytest.raises(ValueError):
        validate_rca({"claims": [{"hypothesis": "Invented", "evidence_ids": ["E99"]}]}, {"E1"})


def test_role_boundaries():
    assert permitted("ingest", "POST", "/api/v1/executions")
    assert not permitted("ingest", "GET", "/api/v1/failures")
    assert not permitted("viewer", "POST", "/api/v1/failures/123/feedback")
    assert permitted("analyst", "POST", "/api/v1/failures/123/enrich")
    assert not permitted("analyst", "POST", "/api/v1/failures/123/deliver/github")
    assert permitted("admin", "POST", "/api/v1/failures/123/deliver/github")


def test_redaction_on_ingest():
    payload = FailureCreate.model_validate({"repo":"demo","environment":"qa","test_name":"login","suite":"web","run_id":"1",
      "evidence":{"exception":"Authorization: Bearer abc123 password=secretvalue user@example.org",
      "http_calls":[{"url":"https://user:pass@inventory.internal/inventory/123?token=secretvalue","status":503}],
      "extra":{"api_key":"secretvalue"}}})
    dumped = str(payload.evidence.model_dump())
    assert "secretvalue" not in dumped
    assert "user@example.org" not in dumped
    assert "user:pass" not in dumped
    assert "abc123" not in dumped
    assert payload.evidence.http_calls[0].url == "https://inventory.internal/inventory/123"


def test_learning_requires_consensus():
    assert consensus(["Inventory"]) is None
    assert consensus(["Inventory","Payments"]) is None
    assert consensus(["Inventory","Inventory"]) == "Inventory"
