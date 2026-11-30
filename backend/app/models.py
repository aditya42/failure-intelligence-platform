import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class FailureIncident(Base):
    __tablename__ = "failure_incidents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    test_name: Mapped[str] = mapped_column(String(500), index=True)
    suite: Mapped[str] = mapped_column(String(255), index=True)
    run_id: Mapped[str] = mapped_column(String(255), index=True)
    repo: Mapped[str] = mapped_column(String(255), index=True)
    branch: Mapped[str] = mapped_column(String(255))
    commit_sha: Mapped[str] = mapped_column(String(64))
    environment: Mapped[str] = mapped_column(String(100), index=True)
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict)
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    job: Mapped["AnalysisJob | None"] = relationship(back_populates="incident", uselist=False)

    analyses: Mapped[list["FailureAnalysis"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by=lambda: (FailureAnalysis.created_at, FailureAnalysis.id),
    )


class FailureAnalysis(Base):
    __tablename__ = "failure_analyses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("failure_incidents.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(80), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    probable_root_cause: Mapped[str] = mapped_column(String(255), index=True)
    evidence_summary: Mapped[str] = mapped_column(Text)
    failed_dependency: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    endpoint_signature: Mapped[str | None] = mapped_column(String(500), nullable=True, index=True)
    error_tokens: Mapped[list] = mapped_column(JSONB, default=list)
    historical_similarity: Mapped[float] = mapped_column(Float, default=0)
    previous_incidents: Mapped[int] = mapped_column(default=0)
    recommended_owner: Mapped[str] = mapped_column(String(255), default="Unassigned")
    reasoning: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    incident: Mapped[FailureIncident] = relationship(back_populates="analyses")


class ComponentOwner(Base):
    __tablename__ = "component_owners"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255))
    owner_team: Mapped[str] = mapped_column(String(255), index=True)
    contact: Mapped[str | None] = mapped_column(String(255), nullable=True)


Index("ix_incidents_repo_env_created", FailureIncident.repo, FailureIncident.environment, FailureIncident.created_at)
Index("ix_analyses_category_created", FailureAnalysis.category, FailureAnalysis.created_at)


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (
        UniqueConstraint("repo", "idempotency_key", name="uq_analysis_job_repo_key"),
        Index("ix_analysis_jobs_claim", "status", "available_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("failure_incidents.id", ondelete="CASCADE"), unique=True
    )
    repo: Mapped[str] = mapped_column(String(255))
    idempotency_key: Mapped[str] = mapped_column(String(255))
    payload_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_error: Mapped[str | None] = mapped_column(String(255), nullable=True)
    incident: Mapped[FailureIncident] = relationship(back_populates="job")
