from dataclasses import dataclass

from app.services.classifier import Classification
from app.services.normalizer import NormalizedEvidence


@dataclass(slots=True)
class RCAResult:
    probable_root_cause: str
    failed_dependency: str | None
    evidence_summary: str
    reasoning: str


def _service_name(features: NormalizedEvidence) -> str | None:
    host = (features.strongest_http_host or "").lower()
    path = (features.strongest_http_path or "").lower()

    candidates = [
        ("inventory", "Inventory API"),
        ("payment", "Payment API"),
        ("checkout", "Checkout API"),
        ("auth", "Authentication Service"),
        ("identity", "Identity Service"),
        ("catalog", "Catalog API"),
        ("search", "Search API"),
        ("translation", "Translation Service"),
    ]
    for marker, display in candidates:
        if marker in host or marker in path:
            return display

    if features.strongest_http_host:
        first = features.strongest_http_host.split(".")[0].replace("-", " ").replace("_", " ").strip()
        return f"{first.title()} Service" if first else None
    return None


def infer_root_cause(
    features: NormalizedEvidence,
    classification: Classification,
) -> RCAResult:
    dependency = _service_name(features)

    if classification.category == "DEPENDENCY_FAILURE":
        root = dependency or "Downstream Dependency"
    elif classification.category == "TEST_DATA_FAILURE":
        root = "Test Data / Fixture"
    elif classification.category == "TEST_AUTOMATION_FAILURE":
        root = "Automation Harness / Locator"
    elif classification.category == "ENVIRONMENT_FAILURE":
        root = "Test Environment"
    elif classification.category == "PRODUCT_DEFECT":
        root = "Application Behavior"
    else:
        root = "Undetermined"

    return RCAResult(
        probable_root_cause=root,
        failed_dependency=dependency if classification.category == "DEPENDENCY_FAILURE" else None,
        evidence_summary=features.evidence_summary,
        reasoning=(
            f"{classification.explanation} "
            f"Strongest evidence: {features.evidence_summary}. "
            "Historical correlation is calculated independently from prior stored analyses."
        ),
    )
