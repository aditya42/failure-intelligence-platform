from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import FailureAnalysis, FailureIncident
from app.schemas import EvidencePayload
from app.services.classifier import classify
from app.services.correlation import CorrelationCandidate, correlate
from app.services.normalizer import normalize_evidence
from app.services.owner import resolve_owner
from app.services.feedback import learned_owner
from app.services.rca import infer_root_cause


class AnalysisPipeline:
    async def analyze(self, db: AsyncSession, incident: FailureIncident, *, commit: bool = True) -> FailureAnalysis:
        evidence = EvidencePayload.model_validate(incident.evidence)
        features = normalize_evidence(evidence)
        classification = classify(features)
        rca = infer_root_cause(features, classification)

        # Only the latest analysis of each earlier incident in this environment.
        # DISTINCT ON is supported by the PostgreSQL system of record.
        latest = (
            select(FailureAnalysis)
            .join(FailureIncident, FailureIncident.id == FailureAnalysis.incident_id)
            .where(
                FailureIncident.id != incident.id,
                FailureIncident.environment == incident.environment,
                FailureIncident.created_at < incident.created_at,
            )
            .distinct(FailureAnalysis.incident_id)
            .order_by(FailureAnalysis.incident_id, FailureAnalysis.created_at.desc(), FailureAnalysis.id.desc())
            .subquery()
        )
        from sqlalchemy.orm import aliased
        historical = aliased(FailureAnalysis, latest)
        result = await db.execute(
            select(historical).order_by(historical.created_at.desc(), historical.id.desc()).limit(settings.history_limit)
        )
        history_rows = result.scalars().all()

        current = CorrelationCandidate(
            category=classification.category,
            probable_root_cause=rca.probable_root_cause,
            endpoint_signature=features.endpoint_signature,
            error_tokens=features.error_tokens,
        )
        history = [
            CorrelationCandidate(
                category=row.category,
                probable_root_cause=row.probable_root_cause,
                endpoint_signature=row.endpoint_signature,
                error_tokens=row.error_tokens or [],
            )
            for row in history_rows
            if row.incident_id != incident.id
        ]
        correlation = correlate(current, history, settings.correlation_threshold)
        owner = await resolve_owner(db, rca.probable_root_cause, rca.failed_dependency)

        learned = await learned_owner(db, incident, classification.category, features.endpoint_signature)
        if learned and learned != 'Unassigned':
            owner = learned
            rca.reasoning += ' Owner recommendation informed by at least two consistent reviewed historical incidents.'

        analysis = FailureAnalysis(
            incident_id=incident.id,
            category=classification.category,
            confidence=classification.confidence,
            probable_root_cause=rca.probable_root_cause,
            evidence_summary=rca.evidence_summary,
            failed_dependency=rca.failed_dependency,
            endpoint_signature=features.endpoint_signature,
            error_tokens=features.error_tokens,
            historical_similarity=correlation.best_similarity,
            previous_incidents=correlation.previous_incidents,
            recommended_owner=owner,
            reasoning=rca.reasoning,
        )
        db.add(analysis)
        await db.flush()
        if commit:
            await db.commit()
        await db.refresh(analysis)
        return analysis


pipeline = AnalysisPipeline()
