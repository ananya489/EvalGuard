import uuid

from datetime import datetime
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.constants.experiment import (
    ExperimentStatus,
    EvaluationMetric,
)

from app.schemas.llm_model import LLMProvider


class ExperimentModelCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    llm_model_id: uuid.UUID

    temperature: float | None = Field(
        default=None,
        ge=0,
        le=2,
    )

    max_tokens: int | None = Field(
        default=None,
        ge=1,
        le=2147483647,
    )

    timeout_seconds: int | None = Field(
        default=None,
        ge=1,
        le=600,
    )


class ExperimentCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )

    name: str = Field(
        min_length=3,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    dataset_version_id: uuid.UUID

    models: list[ExperimentModelCreate] = Field(
        min_length=1,
        max_length=10,
    )

    metrics: list[EvaluationMetric] = Field(
        min_length=1,
        max_length=4,
    )

    system_prompt: str | None = Field(
        default=None,
        max_length=10000,
    )

    # Registered model used as the judge; required only for llm_judge.
    judge_model_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_judge(self) -> "ExperimentCreate":

        uses_judge = EvaluationMetric.LLM_JUDGE in self.metrics

        if uses_judge and self.judge_model_id is None:
            raise ValueError(
                "judge_model_id is required when llm_judge is selected"
            )

        if not uses_judge and self.judge_model_id is not None:
            raise ValueError(
                "judge_model_id is only allowed with the llm_judge metric"
            )

        return self

    @field_validator("models")
    @classmethod
    def validate_unique_models(
        cls,
        models: list[ExperimentModelCreate],
    ) -> list[ExperimentModelCreate]:

        model_ids = [
            model.llm_model_id for model in models
        ]

        if len(model_ids) != len(set(model_ids)):
            raise ValueError(
                "Duplicate models are not allowed"
            )

        return models

    @field_validator("metrics")
    @classmethod
    def validate_unique_metrics(
        cls,
        metrics: list[EvaluationMetric],
    ) -> list[EvaluationMetric]:

        if len(metrics) != len(set(metrics)):
            raise ValueError(
                "Duplicate metrics are not allowed"
            )

        return metrics


class ExperimentUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str | None = Field(
        default=None,
        min_length=3,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    @field_validator("name")
    @classmethod
    def validate_name(
        cls,
        value: str | None,
    ) -> str:

        if value is None:
            raise ValueError("Name cannot be null")

        return value


class ExperimentModelResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: uuid.UUID
    experiment_id: uuid.UUID
    llm_model_id: uuid.UUID

    model_name: str
    provider: LLMProvider
    model_identifier: str

    temperature: float
    max_tokens: int
    timeout_seconds: int

    input_cost_per_million: Decimal | None
    output_cost_per_million: Decimal | None

    created_at: datetime


class ExperimentResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: uuid.UUID
    project_id: uuid.UUID
    dataset_version_id: uuid.UUID

    name: str
    description: str | None

    status: ExperimentStatus
    metrics: list[EvaluationMetric]

    system_prompt: str | None

    test_case_count: int
    total_tasks: int

    created_at: datetime
    updated_at: datetime

    started_at: datetime | None
    completed_at: datetime | None

    parent_experiment_id: uuid.UUID | None = None

    judge_llm_model_id: uuid.UUID | None = None
    judge_provider: LLMProvider | None = None
    judge_model_identifier: str | None = None
    judge_timeout_seconds: int | None = None


class ExperimentDetailResponse(ExperimentResponse):

    models: list[ExperimentModelResponse]


class ExperimentListResponse(BaseModel):

    items: list[ExperimentResponse]

    total: int = Field(ge=0)

    limit: int = Field(ge=1, le=100)

    offset: int = Field(ge=0)