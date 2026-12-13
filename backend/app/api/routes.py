from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Header
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import AnalysisJob, ComponentOwner, FailureAnalysis, FailureIncident
from app.schemas import AnalysisOut, FailureCreate, FailureOut, JobOut, OwnerOut, StatsOut
from app.services.pipeline import pipeline
from app.services.jobs import enqueue
from app.services.stability import Decision, History, evaluate

router = APIRouter(prefix="/api/v1")


def to_failure_out(incident: FailureIncident) -> FailureOut:
    latest = incident.analyses[-1] if incident.analyses else None
    return FailureOut(
        id=incident.id,
        test_name=incident.test_name,
        suite=incident.suite,
        run_id=incident.run_id,
        repo=incident.repo,
        branch=incident.branch,
        commit_sha=incident.commit_sha,
        environment=incident.environment,
        evidence=incident.evidence,
        tags=incident.tags,
        created_at=incident.created_at,
        analysis=AnalysisOut.model_validate(latest) if latest else None,
        job=JobOut.model_validate(incident.job) if incident.job else None,
    )


@router.post("/failures", response_model=FailureOut, status_code=201)
async def create_failure(payload: FailureCreate, db: AsyncSession = Depends(get_db)) -> FailureOut:
    incident = FailureIncident(
        test_name=payload.test_name,
        suite=payload.suite,
        run_id=payload.run_id,
        repo=payload.repo,
        branch=payload.branch,
        commit_sha=payload.commit_sha,
        environment=payload.environment,
        evidence=payload.evidence.model_dump(mode="json"),
        tags=payload.tags,
    )
    db.add(incident)
    await db.flush()
    await pipeline.analyze(db, incident)

    result = await db.execute(
        select(FailureIncident)
        .options(selectinload(FailureIncident.analyses), selectinload(FailureIncident.job))
        .where(FailureIncident.id == incident.id)
    )
    return to_failure_out(result.scalar_one())


@router.post("/failure-jobs", response_model=JobOut, status_code=202)
async def submit_failure(
    payload: FailureCreate,
    idempotency_key: str = Header(min_length=1, max_length=255),
    db: AsyncSession = Depends(get_db),
) -> JobOut:
    return JobOut.model_validate(await enqueue(db, payload, idempotency_key))


@router.get("/failure-jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: UUID, db: AsyncSession = Depends(get_db)) -> JobOut:
    job = await db.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return JobOut.model_validate(job)


@router.get("/failures", response_model=list[FailureOut])
async def list_failures(
    category: str | None = None,
    environment: str | None = None,
    search: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> list[FailureOut]:
    stmt = (
        select(FailureIncident)
        .options(selectinload(FailureIncident.analyses), selectinload(FailureIncident.job))
        .order_by(desc(FailureIncident.created_at))
        .limit(limit)
    )
    if environment:
        stmt = stmt.where(FailureIncident.environment == environment)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                FailureIncident.test_name.ilike(pattern),
                FailureIncident.suite.ilike(pattern),
                FailureIncident.repo.ilike(pattern),
            )
        )

    if category:
        latest_category = (
            select(FailureAnalysis.category)
            .where(FailureAnalysis.incident_id == FailureIncident.id)
            .order_by(FailureAnalysis.created_at.desc(), FailureAnalysis.id.desc())
            .limit(1)
            .scalar_subquery()
        )
        stmt = stmt.where(latest_category == category)
    rows = (await db.execute(stmt)).scalars().unique().all()
    return [to_failure_out(row) for row in rows]


@router.get("/failures/{incident_id}", response_model=FailureOut)
async def get_failure(incident_id: UUID, db: AsyncSession = Depends(get_db)) -> FailureOut:
    result = await db.execute(
        select(FailureIncident)
        .options(selectinload(FailureIncident.analyses), selectinload(FailureIncident.job))
        .where(FailureIncident.id == incident_id)
    )
    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=404, detail="Failure incident not found")
    return to_failure_out(incident)


@router.post("/failures/{incident_id}/reanalyze", response_model=AnalysisOut)
async def reanalyze_failure(incident_id: UUID, db: AsyncSession = Depends(get_db)) -> AnalysisOut:
    incident = await db.get(FailureIncident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Failure incident not found")
    job = (await db.execute(select(AnalysisJob).where(AnalysisJob.incident_id == incident_id).with_for_update())).scalar_one_or_none()
    if job and job.status != "completed":
        raise HTTPException(status_code=409, detail="Queued or failed job cannot be reanalyzed through this endpoint")
    # Serialize synchronous reanalysis too.
    await db.execute(select(FailureIncident.id).where(FailureIncident.id == incident_id).with_for_update())
    analysis = await pipeline.analyze(db, incident)
    return AnalysisOut.model_validate(analysis)


@router.get("/owners", response_model=list[OwnerOut])
async def list_owners(db: AsyncSession = Depends(get_db)) -> list[OwnerOut]:
    rows = (await db.execute(select(ComponentOwner).order_by(ComponentOwner.display_name))).scalars().all()
    return [OwnerOut.model_validate(row) for row in rows]


@router.get("/stats", response_model=StatsOut)
async def stats(db: AsyncSession = Depends(get_db)) -> StatsOut:
    total = (await db.execute(select(func.count(FailureIncident.id)))).scalar_one()
    day_ago = datetime.now(timezone.utc) - timedelta(hours=24)
    incidents_24h = (
        await db.execute(
            select(func.count(FailureIncident.id)).where(FailureIncident.created_at >= day_ago)
        )
    ).scalar_one()

    latest_analysis_subq = (
        select(
            FailureAnalysis.incident_id,
            func.max(FailureAnalysis.created_at).label("max_created_at"),
        )
        .group_by(FailureAnalysis.incident_id)
        .subquery()
    )
    latest = (
        select(FailureAnalysis)
        .join(
            latest_analysis_subq,
            (FailureAnalysis.incident_id == latest_analysis_subq.c.incident_id)
            & (FailureAnalysis.created_at == latest_analysis_subq.c.max_created_at),
        )
        .subquery()
    )

    category_rows = (
        await db.execute(
            select(latest.c.category, func.count())
            .group_by(latest.c.category)
            .order_by(func.count().desc())
        )
    ).all()
    root_rows = (
        await db.execute(
            select(latest.c.probable_root_cause, func.count().label("count"))
            .group_by(latest.c.probable_root_cause)
            .order_by(desc("count"))
            .limit(5)
        )
    ).all()
    avg_conf = (await db.execute(select(func.avg(latest.c.confidence)))).scalar_one_or_none() or 0.0

    return StatsOut(
        total_incidents=total,
        incidents_24h=incidents_24h,
        category_distribution={category: count for category, count in category_rows},
        top_root_causes=[{"name": name, "count": count} for name, count in root_rows],
        average_confidence=round(float(avg_conf), 3),
    )


@router.post("/stability/evaluate", response_model=Decision)
def evaluate_stability(history: History) -> Decision:
    """Evaluate one test/environment, oldest run first. No incident or CI mutation."""
    return evaluate(history)
