"""Conservative learning from distinct human-reviewed incidents."""
from sqlalchemy import select
from app.enterprise_models import EngineerFeedback
from app.models import FailureAnalysis, FailureIncident


def consensus(owners):
    # A unanimous set of at least two distinct reviewed examples is required.
    return owners[0] if len(owners) >= 2 and len(set(owners)) == 1 else None


async def learned_owner(db, incident, category, endpoint_signature):
    if not endpoint_signature:
        return None
    latest = (
        select(EngineerFeedback)
        .distinct(EngineerFeedback.incident_id)
        .order_by(EngineerFeedback.incident_id, EngineerFeedback.created_at.desc(), EngineerFeedback.id.desc())
        .subquery()
    )
    rows = (await db.execute(
        select(latest.c.owner)
        .join(FailureAnalysis, FailureAnalysis.id == latest.c.analysis_id)
        .join(FailureIncident, FailureIncident.id == latest.c.incident_id)
        .where(FailureIncident.created_at < incident.created_at,
               FailureIncident.environment == incident.environment,
               FailureIncident.repo == incident.repo,
               FailureAnalysis.endpoint_signature == endpoint_signature,
               latest.c.category == category,
               latest.c.verdict.in_(["accepted", "corrected"]),
               latest.c.owner.is_not(None))
        .limit(100)
    )).scalars().all()
    return consensus(rows)
