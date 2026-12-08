import uuid

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.constants.experiment import EvaluationMetric, ExperimentStatus
from app.constants.job import JobStatus
from app.schemas.llm_model import LLMProvider


# Per-job results

class MetricScoreView(BaseModel):

    score: float | None
    error_code: str | None
    details: dict[str, Any] | None


class ResultItem(BaseModel):

    job_id: uuid.UUID
    job_status: JobStatus
    attempt_count: int
    last_error_code: str | None

    experiment_model_id: uuid.UUID
    model_name: str
    provider: LLMProvider
    model_identifier: str

    test_case_id: uuid.UUID
    test_case_position: int
    input: str
    expected_output: str

    response_text: str | None
    finish_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float | None
    cost_usd: Decimal | None

    scores: dict[EvaluationMetric, MetricScoreView]


class ResultListResponse(BaseModel):

    items: list[ResultItem]

    total: int = Field(ge=0)

    limit: int = Field(ge=1, le=100)

    offset: int = Field(ge=0)


# Summary

class JobCounts(BaseModel):

    total: int = 0
    queued: int = 0
    running: int = 0
    succeeded: int = 0
    failed: int = 0
    cancelled: int = 0


class MetricSummary(BaseModel):

    metric: EvaluationMetric
    mean: float | None
    min: float | None
    max: float | None
    scored: int
    errors: int


class LatencySummary(BaseModel):

    mean_ms: float | None
    p50_ms: float | None
    p95_ms: float | None


class TokenSummary(BaseModel):

    input_total: int | None
    output_total: int | None
    input_mean: float | None
    output_mean: float | None


class CostSummary(BaseModel):

    total_usd: Decimal | None
    mean_usd: Decimal | None
    known_cost_results: int


class AggregateSummary(BaseModel):

    jobs: JobCounts
    results: int
    metrics: list[MetricSummary]
    latency: LatencySummary
    tokens: TokenSummary
    cost: CostSummary


class ModelSummary(AggregateSummary):

    experiment_model_id: uuid.UUID
    model_name: str
    provider: LLMProvider
    model_identifier: str

    # 1-based rank by mean of the primary metric; None when unscored.
    rank: int | None


class ExperimentSummaryResponse(BaseModel):

    experiment_id: uuid.UUID
    experiment_status: ExperimentStatus
    is_final: bool

    primary_metric: EvaluationMetric
    selected_metrics: list[EvaluationMetric]

    overall: AggregateSummary
    models: list[ModelSummary]
