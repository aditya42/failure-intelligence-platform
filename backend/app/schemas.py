from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class HttpCall(BaseModel):
    method: str = "GET"
    url: str
    status: int | None = None
    duration_ms: float | None = None


class EvidencePayload(BaseModel):
    exception: str | None = None
    logs: list[str] = Field(default_factory=list)
    http_calls: list[HttpCall] = Field(default_factory=list)
    screenshot_url: str | None = None
    trace_url: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class FailureCreate(BaseModel):
    test_name: str
    suite: str
    run_id: str
    repo: str
    branch: str = "unknown"
    commit_sha: str = "unknown"
    environment: str = "unknown"
    evidence: EvidencePayload = Field(default_factory=EvidencePayload)
    tags: list[str] = Field(default_factory=list)


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category: str
    confidence: float
    probable_root_cause: str
    evidence_summary: str
    failed_dependency: str | None
    endpoint_signature: str | None
    historical_similarity: float
    previous_incidents: int
    recommended_owner: str
    reasoning: str
    created_at: datetime


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    status: str
    attempts: int
    last_error: str | None
    created_at: datetime


class FailureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    test_name: str
    suite: str
    run_id: str
    repo: str
    branch: str
    commit_sha: str
    environment: str
    evidence: dict
    tags: list
    created_at: datetime
    analysis: AnalysisOut | None = None
    job: JobOut | None = None


class OwnerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    component_key: str
    display_name: str
    owner_team: str
    contact: str | None


class StatsOut(BaseModel):
    total_incidents: int
    incidents_24h: int
    category_distribution: dict[str, int]
    top_root_causes: list[dict[str, Any]]
    average_confidence: float
