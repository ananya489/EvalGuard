import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.llm.types import LLMResponse
from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_result import EvaluationResult


MAX_FINISH_REASON_LENGTH = 100
MAX_PROVIDER_REQUEST_ID_LENGTH = 255


class EvaluationResultRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_for_job(
        self,
        job: EvaluationJob,
        response: LLMResponse,
    ) -> None:
        """Store the job's result, replacing any earlier write for the job.

        Idempotent by ``job_id``, so an at-least-once retry never creates
        a duplicate result row.
        """

        values = dict(
            response_text=response.text,
            finish_reason=_truncate(
                response.finish_reason,
                MAX_FINISH_REASON_LENGTH,
            ),
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            total_tokens=response.usage.total_tokens,
            latency_ms=response.latency_ms,
            cost_usd=response.cost_usd,
            provider_request_id=_truncate(
                response.provider_request_id,
                MAX_PROVIDER_REQUEST_ID_LENGTH,
            ),
            attempt_number=job.attempt_count,
        )

        statement = insert(EvaluationResult).values(
            id=uuid.uuid4(),
            job_id=job.id,
            experiment_id=job.experiment_id,
            experiment_model_id=job.experiment_model_id,
            test_case_id=job.test_case_id,
            **values,
        )

        statement = statement.on_conflict_do_update(
            index_elements=[EvaluationResult.job_id],
            set_={**values, "updated_at": func.now()},
        )

        self.db.execute(statement)

    def get_by_job(
        self,
        job_id: uuid.UUID,
    ) -> EvaluationResult | None:

        return self.db.execute(
            select(EvaluationResult).where(
                EvaluationResult.job_id == job_id
            )
        ).scalar_one_or_none()


def _truncate(value: str | None, length: int) -> str | None:

    if value is None:
        return None

    return value[:length]
