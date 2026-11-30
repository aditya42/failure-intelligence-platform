"""Optional single-instance enrichment worker."""
import asyncio
import logging
from sqlalchemy import select
from app.config import settings
from app.database import SessionLocal, engine
from app.enterprise_models import AIEnrichment
from app.models import FailureIncident, FailureAnalysis
from app.services.ai import enrich

async def run():
    if not (settings.embedding_model or settings.rca_model):
        raise RuntimeError("Configure an AI model before starting the AI worker")
    try:
        while True:
            try:
                async with SessionLocal() as db:
                    latest = select(FailureAnalysis.id).where(FailureAnalysis.incident_id == FailureIncident.id).order_by(
                        FailureAnalysis.created_at.desc(), FailureAnalysis.id.desc()).limit(1).correlate(FailureIncident).scalar_subquery()
                    incident_id = (await db.execute(select(FailureIncident.id).outerjoin(AIEnrichment, AIEnrichment.incident_id == FailureIncident.id)
                        .where(latest.is_not(None), (AIEnrichment.analysis_id.is_(None) | (AIEnrichment.analysis_id != latest)))
                        .order_by(FailureIncident.created_at).limit(1))).scalar_one_or_none()
                if incident_id:
                    await enrich(incident_id)
                await asyncio.sleep(5 if incident_id else 15)
            except Exception as exc:
                logging.warning("Enrichment worker error: %s", type(exc).__name__)
                await asyncio.sleep(15)
    finally:
        await engine.dispose()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
