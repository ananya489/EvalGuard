import uuid

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.constants.experiment import EvaluationMetric


class ActivityEventType(StrEnum):

    PROJECT = "project"
    DATASET = "dataset"
    MODEL = "model"
    EXPERIMENT = "experiment"
    JOB = "job"
    WORKER = "worker"
    AUTH = "auth"


class ActivitySeverity(StrEnum):

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ActivityEventResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    occurred_at: datetime
    event_type: ActivityEventType
    action: str
    severity: ActivitySeverity
    resource_type: str
    resource_id: uuid.UUID
    project_id: uuid.UUID | None
    experiment_id: uuid.UUID | None
    message: str
    details: dict[str, Any] | None


class ActivityListResponse(BaseModel):

    items: list[ActivityEventResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class HistoryItem(BaseModel):

    experiment_id: uuid.UUID
    name: str
    parent_experiment_id: uuid.UUID | None
    dataset_version_id: uuid.UUID
    completed_at: datetime | None

    primary_metric: EvaluationMetric
    primary_mean: float | None
    metric_means: dict[EvaluationMetric, float | None]

    total_jobs: int
    failed_jobs: int
    results: int
    mean_latency_ms: float | None
    total_cost_usd: Decimal | None


class ProjectHistoryResponse(BaseModel):

    project_id: uuid.UUID
    items: list[HistoryItem]
