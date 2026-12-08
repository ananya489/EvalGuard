import uuid

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.constants.quality import GateMetric


RATIO_METRICS = {
    GateMetric.CORRECTNESS_MIN,
    GateMetric.PASS_RATE_MIN,
    GateMetric.ERROR_RATE_MAX,
}


# Baselines

class BaselineSet(BaseModel):

    model_config = ConfigDict(extra="forbid")

    experiment_id: uuid.UUID


class BaselineResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    project_id: uuid.UUID
    experiment_id: uuid.UUID
    set_at: datetime


# Gates

class QualityGateCreate(BaseModel):

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    name: str = Field(min_length=3, max_length=150)
    metric: GateMetric
    threshold: float = Field(ge=0)
    enabled: bool = True

    @model_validator(mode="after")
    def ratio_threshold(self) -> "QualityGateCreate":
        if self.metric in RATIO_METRICS and self.threshold > 1:
            raise ValueError(f"{self.metric.value} threshold must be between 0 and 1")
        return self


class QualityGateUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    name: str | None = Field(default=None, min_length=3, max_length=150)
    threshold: float | None = Field(default=None, ge=0)
    enabled: bool | None = None

    @field_validator("name", "enabled")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class QualityGateResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    metric: GateMetric
    threshold: float
    enabled: bool
    created_at: datetime
    updated_at: datetime


class QualityGateListResponse(BaseModel):

    items: list[QualityGateResponse]


# Evaluation

class RunStats(BaseModel):

    correctness_metric: str
    correctness: float | None
    pass_rate: float | None
    error_rate: float | None
    latency_p95_ms: float | None
    cost_usd: Decimal | None
    metric_means: dict[str, float | None]


class GateResult(BaseModel):

    gate_id: uuid.UUID
    name: str
    metric: GateMetric
    threshold: float
    actual: float | None
    status: Literal["passed", "failed", "skipped"]
    reason: str


class GateCheckResponse(BaseModel):

    experiment_id: uuid.UUID
    baseline_experiment_id: uuid.UUID | None
    passed: bool
    stats: RunStats
    results: list[GateResult]


# Regression comparison

class MetricDelta(BaseModel):

    metric: str
    baseline: float | None
    candidate: float | None
    delta_points: float | None
    delta_relative_pct: float | None
    severity: Literal["none", "minor", "major", "critical"]


class CaseChange(BaseModel):

    test_case_id: uuid.UUID
    llm_model_id: uuid.UUID
    position: int
    input: str
    baseline_score: float | None
    candidate_score: float | None


class CategoryDelta(BaseModel):

    category: str
    baseline: float | None
    candidate: float | None
    delta_points: float | None


class RegressionResponse(BaseModel):

    baseline_id: uuid.UUID
    candidate_id: uuid.UUID
    compatible: bool
    issues: list[str]
    deltas: list[MetricDelta]
    newly_failed: list[CaseChange]
    improved: list[CaseChange]
    category_deltas: list[CategoryDelta]
    gate_check: GateCheckResponse
