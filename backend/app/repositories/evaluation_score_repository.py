import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.evaluation.scorer import SCORER_VERSION, ScoreOutcome
from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_score import EvaluationScore


class EvaluationScoreRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_for_job(
        self,
        job: EvaluationJob,
        outcomes: list[ScoreOutcome],
    ) -> None:
        """Store each metric outcome, idempotent per (job_id, metric)."""

        for outcome in outcomes:

            values = dict(
                score=outcome.score,
                details=outcome.details,
                error_code=outcome.error_code,
                scorer_version=SCORER_VERSION,
            )

            statement = insert(EvaluationScore).values(
                id=uuid.uuid4(),
                job_id=job.id,
                experiment_id=job.experiment_id,
                experiment_model_id=job.experiment_model_id,
                test_case_id=job.test_case_id,
                metric=outcome.metric.value,
                **values,
            ).on_conflict_do_update(
                index_elements=[
                    EvaluationScore.job_id,
                    EvaluationScore.metric,
                ],
                set_={**values, "updated_at": func.now()},
            )

            self.db.execute(statement)

    def list_by_job(self, job_id: uuid.UUID) -> list[EvaluationScore]:

        return list(
            self.db.scalars(
                select(EvaluationScore)
                .where(EvaluationScore.job_id == job_id)
                .order_by(EvaluationScore.metric)
            )
        )
