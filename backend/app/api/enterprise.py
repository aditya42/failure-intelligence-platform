from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.enterprise_models import AIEnrichment, EngineerFeedback, ExecutionAttempt, IntegrationDelivery
from app.models import FailureAnalysis, FailureIncident, AnalysisJob, utcnow
from app.security import redact_text
from app.services.ai import enrich
from app.services.integrations import configured, deliver

router = APIRouter(prefix="/api/v1")
Category = Literal["DEPENDENCY_FAILURE", "ENVIRONMENT_FAILURE", "TEST_DATA_FAILURE", "TEST_AUTOMATION_FAILURE", "PRODUCT_DEFECT", "UNKNOWN"]


class Attempt(BaseModel):
    repo: str = Field(min_length=1, max_length=255)
    environment: str = Field(min_length=1, max_length=100)
    run_id: str = Field(min_length=1, max_length=255)
    test_key: str = Field(min_length=1, max_length=500)
    test_name: str = Field(min_length=1, max_length=500)
    retry: int = Field(ge=0, le=100)
    status: Literal["passed", "failed", "timedOut", "skipped", "interrupted"]


class Feedback(BaseModel):
    analysis_id: UUID
    verdict: Literal["accepted", "corrected", "rejected"]
    category: Category | None = None
    owner: str | None = Field(default=None, max_length=255)
    root_cause: str | None = Field(default=None, max_length=255)
    note: str = Field(default="", max_length=2000)


@router.post("/executions", status_code=202)
async def execution(payload: Attempt, db: AsyncSession = Depends(get_db)):
    stmt = insert(ExecutionAttempt).values(**payload.model_dump()).on_conflict_do_nothing(
        index_elements=["repo", "environment", "run_id", "test_key", "retry"])
    await db.execute(stmt)
    await db.commit()
    return {"status": "accepted"}


@router.get("/flakiness")
async def flakiness(days: int = Query(30, ge=1, le=90), db: AsyncSession = Depends(get_db)):
    # Observed fail then later pass within the same run; exclude skipped/interrupted.
    runs = (select(ExecutionAttempt.repo, ExecutionAttempt.environment, ExecutionAttempt.test_key,
                   ExecutionAttempt.run_id, func.max(ExecutionAttempt.test_name).label("test_name"),
                   func.min(ExecutionAttempt.retry).filter(ExecutionAttempt.status.in_(["failed", "timedOut"])).label("first_fail"),
                   func.max(ExecutionAttempt.retry).filter(ExecutionAttempt.status == "passed").label("last_pass"))
            .where(ExecutionAttempt.created_at >= utcnow() - timedelta(days=days),
                   ExecutionAttempt.status.in_(["passed", "failed", "timedOut"]))
            .group_by(ExecutionAttempt.repo, ExecutionAttempt.environment, ExecutionAttempt.test_key, ExecutionAttempt.run_id).subquery())
    flaky = func.count().filter(runs.c.last_pass > runs.c.first_fail)
    rows = (await db.execute(select(runs.c.repo, runs.c.environment, runs.c.test_key,
        func.max(runs.c.test_name).label("test_name"), func.count().label("observed_runs"), flaky.label("flaky_runs"))
        .group_by(runs.c.repo, runs.c.environment, runs.c.test_key)
        .order_by(flaky.desc()).limit(200))).mappings().all()
    return [{"repo": r["repo"], "environment": r["environment"], "test_key": r["test_key"], "test_name": r["test_name"],
             "observed_runs": r["observed_runs"], "flaky_runs": r["flaky_runs"], "rate": r["flaky_runs"] / r["observed_runs"]} for r in rows]


@router.post("/failures/{incident_id}/feedback", status_code=201)
async def submit_feedback(incident_id: UUID, payload: Feedback, db: AsyncSession = Depends(get_db)):
    analysis = await db.get(FailureAnalysis, payload.analysis_id)
    if analysis is None or analysis.incident_id != incident_id:
        raise HTTPException(404, "Analysis not found for incident")
    if payload.verdict == "corrected" and not any([payload.category, payload.owner, payload.root_cause]):
        raise HTTPException(422, "Provide at least one correction")
    if payload.verdict == "accepted":
        category, owner, root = analysis.category, analysis.recommended_owner, analysis.probable_root_cause
    else:
        category = payload.category or analysis.category
        owner = payload.owner or analysis.recommended_owner
        root = payload.root_cause or analysis.probable_root_cause
    row = EngineerFeedback(incident_id=incident_id, analysis_id=analysis.id, verdict=payload.verdict,
        category=category, owner=redact_text(owner), root_cause=redact_text(root), note=redact_text(payload.note))
    db.add(row)
    await db.commit()
    return {"id": row.id, "verdict": row.verdict}


@router.get("/failures/{incident_id}/feedback")
async def feedback_history(incident_id: UUID, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(EngineerFeedback).where(EngineerFeedback.incident_id == incident_id)
            .order_by(EngineerFeedback.created_at.desc()).limit(100))).scalars().all()
    return [{"id": r.id, "analysis_id": r.analysis_id, "verdict": r.verdict, "category": r.category,
             "owner": r.owner, "root_cause": r.root_cause, "note": r.note, "created_at": r.created_at} for r in rows]


@router.post("/failures/{incident_id}/enrich")
async def enrich_failure(incident_id: UUID):
    try:
        return await enrich(incident_id)
    except LookupError:
        raise HTTPException(404, "Analyzed incident not found")


@router.get("/failures/{incident_id}/enrich")
async def read_enrichment(incident_id: UUID, db: AsyncSession = Depends(get_db)):
    row = await db.get(AIEnrichment, incident_id)
    return {"analysis_id": row.analysis_id, **row.result} if row else None


@router.get("/integrations")
async def integration_status():
    return {target: configured(target) for target in ("slack", "jira", "github")}


@router.post("/failures/{incident_id}/deliver/{target}")
async def delivery(incident_id: UUID, target: Literal["slack", "jira", "github"]):
    try:
        return await deliver(incident_id, target)
    except ValueError:
        raise HTTPException(503, "Integration not configured")
    except LookupError:
        raise HTTPException(404, "Analyzed incident not found")


@router.get("/enterprise/stats")
async def enterprise_stats(db: AsyncSession = Depends(get_db)):
    jobs = (await db.execute(select(AnalysisJob.status, func.count()).group_by(AnalysisJob.status))).all()
    feedback = (await db.execute(select(EngineerFeedback.verdict, func.count()).group_by(EngineerFeedback.verdict))).all()
    deliveries = (await db.execute(select(IntegrationDelivery.status, func.count()).group_by(IntegrationDelivery.status))).all()
    return {"jobs": dict(jobs), "feedback": dict(feedback), "deliveries": dict(deliveries)}
