"""Stateless CI policy. The caller owns the ordered run ledger and quarantine state."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Run(Record):
    run_id: str = Field(min_length=1, max_length=128)
    revision: str = Field(min_length=1, max_length=128)
    outcome: Literal["pass", "fail", "infra", "skip"]


class History(Record):
    repo: str = Field(min_length=1, max_length=200)
    environment: str = Field(min_length=1, max_length=100)
    test_name: str = Field(min_length=1, max_length=500)
    runs: list[Run] = Field(min_length=1, max_length=100)
    quarantined: bool = False
    critical: bool = True
    owner: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def unique_runs(self):
        if len({run.run_id for run in self.runs}) != len(self.runs):
            raise ValueError("Provide one final result per distinct CI run")
        return self


class Decision(Record):
    action: Literal["keep", "review", "quarantine", "reinstate"]
    reason: str
    sample_size: int
    failure_rate: float | None
    transitions: int
    evidence: list[str]


def evaluate(history: History) -> Decision:
    # Only contiguous comparable executions on the current revision count.
    window = []
    for run in reversed(history.runs):
        if run.revision != history.runs[-1].revision or run.outcome in ("infra", "skip"):
            break
        window.append(run)
        if len(window) == 30:
            break
    outcomes = [run.outcome for run in window]
    size = len(window)
    failures = outcomes.count("fail")
    changes = sum(a != b for a, b in zip(outcomes, outcomes[1:]))

    def decide(action, reason):
        return Decision(action=action, reason=reason, sample_size=size,
                        failure_rate=failures / size if size else None,
                        transitions=changes, evidence=[r.run_id for r in reversed(window)])

    if outcomes[:3] == ["fail"] * 3:
        return decide("review", "possible_regression")
    if history.quarantined:
        if outcomes[:10] == ["pass"] * 10:
            return decide("reinstate", "ten_clean_runs")
        return decide("review", "quarantine_requires_follow_up")
    if size < 10:
        return decide("keep", "insufficient_history")
    if failures >= 3 and changes >= 4 and "fail" in outcomes[:5]:
        if history.critical or not history.owner or failures * 2 > size:
            return decide("review", "protected_or_high_failure_rate")
        return decide("quarantine", "repeated_intermittent_failures")
    return decide("keep", "no_recent_flake_pattern")
