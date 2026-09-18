from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ComponentOwner, FailureIncident
from app.schemas import EvidencePayload
from app.services.pipeline import pipeline


OWNERS = [
    ("inventory", "Inventory API", "Inventory Platform", "#inventory-platform"),
    ("payment", "Payment API", "Payments Platform", "#payments-platform"),
    ("authentication", "Authentication Service", "Identity Platform", "#identity-platform"),
    ("catalog", "Catalog API", "Catalog Platform", "#catalog-platform"),
    ("search", "Search API", "Search Platform", "#search-platform"),
    ("automation", "Automation Harness / Locator", "Quality Engineering", "#quality-engineering"),
    ("test data", "Test Data / Fixture", "Test Data Platform", "#test-data"),
    ("environment", "Test Environment", "Developer Platform", "#developer-platform"),
]


SAMPLES = [
    {
        "test_name": "Checkout - reserve inventory",
        "suite": "checkout-regression",
        "run_id": "seed-001",
        "repo": "commerce-tests",
        "branch": "main",
        "commit_sha": "seed001",
        "environment": "qa",
        "evidence": EvidencePayload.model_validate({
            "exception": "Inventory reservation failed",
            "logs": ["reserveInventory failed after 3 attempts"],
            "http_calls": [{"method": "GET", "url": "https://inventory.internal/inventory/123", "status": 503, "duration_ms": 702}],
        }).model_dump(mode="json"),
        "tags": ["checkout", "inventory"],
    },
    {
        "test_name": "Payment authorization",
        "suite": "payments-regression",
        "run_id": "seed-002",
        "repo": "commerce-tests",
        "branch": "main",
        "commit_sha": "seed002",
        "environment": "qa",
        "evidence": EvidencePayload.model_validate({
            "exception": "Payment dependency failed",
            "logs": ["upstream service unavailable"],
            "http_calls": [{"method": "POST", "url": "https://payment.internal/payment/authorize", "status": 502, "duration_ms": 880}],
        }).model_dump(mode="json"),
        "tags": ["payment"],
    },
    {
        "test_name": "PDP product renders",
        "suite": "pdp-regression",
        "run_id": "seed-003",
        "repo": "web-tests",
        "branch": "main",
        "commit_sha": "seed003",
        "environment": "qa",
        "evidence": EvidencePayload.model_validate({
            "exception": "Product not found for test data",
            "logs": ["no eligible product in fixture pool"],
            "http_calls": [{"method": "GET", "url": "https://catalog.internal/catalog/product/987", "status": 404, "duration_ms": 110}],
        }).model_dump(mode="json"),
        "tags": ["pdp", "test-data"],
    },
    {
        "test_name": "Header account menu",
        "suite": "web-smoke",
        "run_id": "seed-004",
        "repo": "web-tests",
        "branch": "main",
        "commit_sha": "seed004",
        "environment": "qa",
        "evidence": EvidencePayload.model_validate({
            "exception": "locator.click: strict mode violation",
            "logs": ["Playwright locator matched 2 elements"],
            "http_calls": [],
        }).model_dump(mode="json"),
        "tags": ["ui", "automation"],
    },
]


async def seed(db: AsyncSession) -> None:
    owner_count = (await db.execute(select(func.count(ComponentOwner.id)))).scalar_one()
    if owner_count == 0:
        for key, display, team, contact in OWNERS:
            db.add(ComponentOwner(component_key=key, display_name=display, owner_team=team, contact=contact))
        await db.commit()

    incident_count = (await db.execute(select(func.count(FailureIncident.id)))).scalar_one()
    if incident_count == 0:
        for item in SAMPLES:
            incident = FailureIncident(**item)
            db.add(incident)
            await db.commit()
            await db.refresh(incident)
            await pipeline.analyze(db, incident)

        # Add repeated inventory incidents so correlation is immediately visible in the UI.
        for index in range(3):
            incident = FailureIncident(
                test_name="Checkout - reserve inventory",
                suite="checkout-regression",
                run_id=f"seed-inventory-{index}",
                repo="commerce-tests",
                branch="main",
                commit_sha=f"seedinv{index}",
                environment="qa",
                evidence=EvidencePayload.model_validate({
                    "exception": "Inventory service unavailable during checkout",
                    "logs": ["inventory request failed"],
                    "http_calls": [{
                        "method": "GET",
                        "url": f"https://inventory.internal/inventory/{1000 + index}",
                        "status": 503,
                        "duration_ms": 600 + index * 20
                    }],
                }).model_dump(mode="json"),
                tags=["checkout", "inventory", "recurring"],
            )
            db.add(incident)
            await db.commit()
            await db.refresh(incident)
            await pipeline.analyze(db, incident)
