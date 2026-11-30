"""Transactional queue backed by the existing PostgreSQL database."""
import hashlib
import json
import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AnalysisJob, FailureIncident, utcnow
from app.schemas import FailureCreate
from app.services.pipeline import pipeline


MAX_ATTEMPTS = 3


def payload_digest(payload: FailureCreate) -> str:
    canonical = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


async def enqueue(db: AsyncSession, payload: FailureCreate, key: str) -> AnalysisJob:
    digest = payload_digest(payload)
    incident = FailureIncident(**payload.model_dump(mode="json"))
    db.add(incident)
    await db.flush()
    job_id = uuid.uuid4()
    statement = (
        insert(AnalysisJob)
        .values(id=job_id, incident_id=incident.id, repo=payload.repo, idempotency_key=key,
                payload_hash=digest, status="queued", attempts=0, available_at=utcnow(), created_at=utcnow())
        .on_conflict_do_nothing(index_elements=["repo", "idempotency_key"])
        .returning(AnalysisJob.id)
    )
    inserted = (await db.execute(statement)).scalar_one_or_none()
    if inserted is None:
        # Roll back the provisional incident; concurrent submissions cannot orphan duplicates.
        await db.rollback()
        existing = (await db.execute(select(AnalysisJob).where(
            AnalysisJob.repo == payload.repo, AnalysisJob.idempotency_key == key
        ))).scalar_one()
        if existing.payload_hash != digest:
            raise HTTPException(status_code=409, detail="Idempotency key already used with a different payload")
        return existing
    await db.commit()
    return await db.get(AnalysisJob, job_id)


async def process_one(db: AsyncSession) -> bool:
    """Hold a row lock until the analysis and job state commit atomically.

    A crashed worker releases the lock and rolls back its transaction.
    A caught analysis error rolls back the savepoint and schedules a bounded retry.
    """
    async with db.begin():
        job = (await db.execute(
            select(AnalysisJob)
            .where(AnalysisJob.status == "queued", AnalysisJob.available_at <= utcnow())
            .order_by(AnalysisJob.available_at, AnalysisJob.created_at, AnalysisJob.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )).scalar_one_or_none()
        if job is None:
            return False
        job.attempts += 1
        try:
            async with db.begin_nested():
                incident = await db.get(FailureIncident, job.incident_id)
                if incident is None:
                    raise RuntimeError("Incident missing")
                await pipeline.analyze(db, incident, commit=False)
        except Exception:
            job.last_error = "Analysis failed; inspect worker logs."
            if job.attempts >= MAX_ATTEMPTS:
                job.status = "failed"
            else:
                job.available_at = utcnow() + timedelta(seconds=2 ** job.attempts)
            import logging
            # Do not log exception messages or raw evidence, which may contain credentials.
            logging.getLogger(__name__).warning("Analysis failed for job %s (attempt %s)", job.id, job.attempts)
        else:
            job.status = "completed"
            job.last_error = None
        return True
