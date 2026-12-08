import uuid

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.constants.experiment import ExperimentStatus
from app.constants.job import JobStatus


class EvaluationJobResponse(BaseModel):
    """Public view of a job. The lease token is never exposed."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: uuid.UUID
    experiment_id: uuid.UUID
    experiment_model_id: uuid.UUID
    test_case_id: uuid.UUID

    status: JobStatus
    priority: int
    attempt_count: int
    max_attempts: int

    available_at: datetime
    worker_id: str | None
    lease_expires_at: datetime | None
    heartbeat_at: datetime | None

    last_error_code: str | None
    last_error: str | None

    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class EvaluationJobListResponse(BaseModel):

    items: list[EvaluationJobResponse]

    total: int = Field(ge=0)

    limit: int = Field(ge=1, le=100)

    offset: int = Field(ge=0)


class ExperimentProgressResponse(BaseModel):

    experiment_id: uuid.UUID
    experiment_status: ExperimentStatus

    total_jobs: int = Field(ge=0)

    queued: int = Field(ge=0)
    running: int = Field(ge=0)
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    cancelled: int = Field(ge=0)

    finished: int = Field(ge=0)

    progress_percent: float = Field(ge=0, le=100)


class ClaimedJob(BaseModel):
    """Internal handle returned to a worker after a successful claim.

    The worker must present ``lease_token`` on every heartbeat,
    completion or failure report for this attempt.
    """

    model_config = ConfigDict(
        from_attributes=True,
        frozen=True,
    )

    id: uuid.UUID
    lease_token: uuid.UUID
    experiment_id: uuid.UUID
    experiment_model_id: uuid.UUID
    test_case_id: uuid.UUID
    attempt_count: int
    max_attempts: int
    lease_expires_at: datetime


class RecoveryResult(BaseModel):

    requeued: int = Field(ge=0)
    failed: int = Field(ge=0)
