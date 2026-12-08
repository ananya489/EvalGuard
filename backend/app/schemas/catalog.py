import uuid

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.experiment import ExperimentModelResponse, ExperimentResponse


class DatasetSummary(BaseModel):

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    version_count: int
    latest_version_id: uuid.UUID | None
    latest_version_number: int | None
    latest_source_format: str | None
    latest_test_case_count: int | None


class DatasetSummaryList(BaseModel):

    items: list[DatasetSummary]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class ExperimentProgressBrief(BaseModel):

    total_jobs: int
    finished: int
    failed: int
    progress_percent: float


class ExperimentOverview(ExperimentResponse):
    """Experiment with everything a list page needs, in one response."""

    dataset_id: uuid.UUID
    dataset_version_number: int
    models: list[ExperimentModelResponse]
    progress: ExperimentProgressBrief


class ExperimentOverviewList(BaseModel):

    items: list[ExperimentOverview]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
