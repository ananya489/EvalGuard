"""Load everything needed to execute one job, in a short read transaction."""

import uuid

from decimal import Decimal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants.experiment import EvaluationMetric
from app.core.exceptions import ResourceNotFoundError
from app.evaluation.scorer import ScoringInput
from app.llm.types import LLMRequest
from app.models.evaluation_job import EvaluationJob
from app.models.experiment import Experiment
from app.models.experiment_model import ExperimentModel
from app.models.test_case import TestCase
from app.schemas.llm_model import LLMProvider


class JobContext(BaseModel):
    """Immutable copy of the job's inputs, detached from any session."""

    model_config = ConfigDict(frozen=True)

    job_id: uuid.UUID

    provider: LLMProvider
    model_identifier: str
    temperature: float
    max_tokens: int
    timeout_seconds: int
    input_cost_per_million: Decimal | None
    output_cost_per_million: Decimal | None

    system_prompt: str | None
    input: str
    context: str | None
    expected_output: str

    metrics: list[EvaluationMetric]
    judge_provider: LLMProvider | None = None
    judge_model_identifier: str | None = None
    judge_timeout_seconds: int | None = None

    def to_scoring_input(self, response_text: str) -> ScoringInput:

        return ScoringInput(
            metrics=self.metrics,
            question=self.input,
            context=self.context,
            expected_output=self.expected_output,
            response_text=response_text,
            judge_provider=self.judge_provider,
            judge_model_identifier=self.judge_model_identifier,
            judge_timeout_seconds=self.judge_timeout_seconds,
        )

    def to_request(self) -> LLMRequest:

        return LLMRequest(
            prompt=build_prompt(self.input, self.context),
            system_prompt=self.system_prompt,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout_seconds=self.timeout_seconds,
        )


def build_prompt(question: str, context: str | None) -> str:
    """Combine a test case's optional context with its input.

    Without context the input is sent unchanged.
    """

    if context is None or not context.strip():
        return question

    return f"Context:\n{context}\n\nQuestion:\n{question}"


def load_job_context(db: Session, job_id: uuid.UUID) -> JobContext:
    """Read the job's snapshot settings, prompt and test case.

    Uses the experiment's immutable model snapshot, never the live
    registry, so registry edits cannot change a running experiment.
    """

    row = db.execute(
        select(
            ExperimentModel.provider,
            ExperimentModel.model_identifier,
            ExperimentModel.temperature,
            ExperimentModel.max_tokens,
            ExperimentModel.timeout_seconds,
            ExperimentModel.input_cost_per_million,
            ExperimentModel.output_cost_per_million,
            Experiment.system_prompt,
            Experiment.metrics,
            Experiment.judge_provider,
            Experiment.judge_model_identifier,
            Experiment.judge_timeout_seconds,
            TestCase.input,
            TestCase.context,
            TestCase.expected_output,
        )
        .select_from(EvaluationJob)
        .join(
            ExperimentModel,
            ExperimentModel.id == EvaluationJob.experiment_model_id,
        )
        .join(Experiment, Experiment.id == EvaluationJob.experiment_id)
        .join(TestCase, TestCase.id == EvaluationJob.test_case_id)
        .where(EvaluationJob.id == job_id)
    ).one_or_none()

    if row is None:
        raise ResourceNotFoundError("Job not found")

    return JobContext(
        job_id=job_id,
        provider=row.provider,
        model_identifier=row.model_identifier,
        temperature=row.temperature,
        max_tokens=row.max_tokens,
        timeout_seconds=row.timeout_seconds,
        input_cost_per_million=row.input_cost_per_million,
        output_cost_per_million=row.output_cost_per_million,
        system_prompt=row.system_prompt,
        input=row.input,
        context=row.context,
        expected_output=row.expected_output,
        metrics=row.metrics,
        judge_provider=row.judge_provider,
        judge_model_identifier=row.judge_model_identifier,
        judge_timeout_seconds=row.judge_timeout_seconds,
    )
