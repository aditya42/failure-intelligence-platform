"""Explicit, administrator-triggered outbound delivery to configured destinations."""
import re
import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from app.config import settings
from app.database import SessionLocal
from app.enterprise_models import IntegrationDelivery
from app.models import FailureAnalysis, FailureIncident
from app.security import redact_text


def configured(target):
    return {
        "slack": bool(settings.slack_webhook_url),
        "jira": bool(settings.jira_base_url and settings.jira_email and settings.jira_api_token and settings.jira_project_key),
        "github": bool(settings.github_token and re.fullmatch(r"[\w.-]+/[\w.-]+", settings.github_issue_repo)),
    }.get(target, False)


async def deliver(incident_id, target):
    if not configured(target):
        raise ValueError("Integration not configured")
    async with SessionLocal() as db:
        incident = await db.get(FailureIncident, incident_id)
        analysis = (await db.execute(select(FailureAnalysis).where(FailureAnalysis.incident_id == incident_id)
                    .order_by(FailureAnalysis.created_at.desc(), FailureAnalysis.id.desc()).limit(1))).scalar_one_or_none()
        if not incident or not analysis:
            raise LookupError("Analyzed incident not found")
        title = redact_text("[Failure intelligence] " + incident.test_name)[:200]
        body = redact_text(f"Incident: {incident_id}\nCategory: {analysis.category}\nProbable cause: {analysis.probable_root_cause}\nOwner: {analysis.recommended_owner}\nEvidence: {analysis.evidence_summary}")
        stmt = insert(IntegrationDelivery).values(incident_id=incident_id, target=target, status="sending").on_conflict_do_nothing(index_elements=["incident_id", "target"]).returning(IntegrationDelivery.id)
        delivery_id = (await db.execute(stmt)).scalar_one_or_none()
        await db.commit()
        if delivery_id is None:
            existing = (await db.execute(select(IntegrationDelivery).where(IntegrationDelivery.incident_id == incident_id, IntegrationDelivery.target == target))).scalar_one()
            return {"status": existing.status, "external_ref": existing.external_ref, "reused": True}
    status, ref = "sent", None
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            if target == "slack":
                response = await client.post(settings.slack_webhook_url, json={"text": title + "\n" + body, "mrkdwn": False})
                response.raise_for_status()
                ref = "webhook accepted"
            elif target == "github":
                response = await client.post("https://api.github.com/repos/" + settings.github_issue_repo + "/issues",
                    headers={"Authorization": "Bearer " + settings.github_token, "Accept": "application/vnd.github+json"},
                    json={"title": title, "body": body})
                response.raise_for_status()
                ref = response.json()["html_url"]
            else:
                response = await client.post(settings.jira_base_url.rstrip("/") + "/rest/api/3/issue",
                    auth=(settings.jira_email, settings.jira_api_token),
                    json={"fields": {"project": {"key": settings.jira_project_key}, "summary": title, "issuetype": {"name": "Bug"},
                    "description": {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": body}]}]}}})
                response.raise_for_status()
                ref = response.json()["key"]
    except (httpx.HTTPError, ValueError, KeyError):
        # A timeout may mean the remote accepted the issue. Never blindly retry.
        status = "needs_review"
    async with SessionLocal() as db:
        record = await db.get(IntegrationDelivery, delivery_id)
        record.status, record.external_ref = status, ref
        await db.commit()
    return {"status": status, "external_ref": ref, "reused": False}
