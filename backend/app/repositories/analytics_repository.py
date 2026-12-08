"""Read-only aggregation queries over jobs, results and scores.

All aggregates are computed in PostgreSQL on request. ``group_by_model``
switches between per-model rows and a single experiment-wide row, so
percentiles are always computed over the right population.
"""

import uuid

from collections.abc import Iterator

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.constants.job import JobStatus
from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_result import EvaluationResult
from app.models.evaluation_score import EvaluationScore
from app.models.experiment_model import ExperimentModel
from app.models.test_case import TestCase


EXPORT_BATCH_SIZE = 500


class AnalyticsRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    # Result rows

    def _results_query(
        self,
        experiment_id: uuid.UUID,
        experiment_model_id: uuid.UUID | None,
        status: JobStatus | None,
    ) -> Select:

        statement = (
            select(
                EvaluationJob.id.label("job_id"),
                EvaluationJob.status.label("job_status"),
                EvaluationJob.attempt_count,
                EvaluationJob.last_error_code,
                ExperimentModel.id.label("experiment_model_id"),
                ExperimentModel.model_name,
                ExperimentModel.provider,
                ExperimentModel.model_identifier,
                TestCase.id.label("test_case_id"),
                TestCase.position.label("test_case_position"),
                TestCase.input,
                TestCase.expected_output,
                EvaluationResult.response_text,
                EvaluationResult.finish_reason,
                EvaluationResult.input_tokens,
                EvaluationResult.output_tokens,
                EvaluationResult.latency_ms,
                EvaluationResult.cost_usd,
            )
            .select_from(EvaluationJob)
            .join(
                ExperimentModel,
                ExperimentModel.id == EvaluationJob.experiment_model_id,
            )
            .join(TestCase, TestCase.id == EvaluationJob.test_case_id)
            .outerjoin(
                EvaluationResult,
                EvaluationResult.job_id == EvaluationJob.id,
            )
            .where(EvaluationJob.experiment_id == experiment_id)
        )

        if experiment_model_id is not None:
            statement = statement.where(
                EvaluationJob.experiment_model_id == experiment_model_id
            )

        if status is not None:
            statement = statement.where(
                EvaluationJob.status == status.value
            )

        return statement

    def list_results(
        self,
        experiment_id: uuid.UUID,
        limit: int,
        offset: int,
        experiment_model_id: uuid.UUID | None = None,
        status: JobStatus | None = None,
    ) -> list:

        statement = (
            self._results_query(experiment_id, experiment_model_id, status)
            .order_by(
                TestCase.position,
                ExperimentModel.model_name,
                EvaluationJob.id,
            )
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.execute(statement))

    def count_results(
        self,
        experiment_id: uuid.UUID,
        experiment_model_id: uuid.UUID | None = None,
        status: JobStatus | None = None,
    ) -> int:

        statement = select(func.count()).select_from(
            self._results_query(
                experiment_id,
                experiment_model_id,
                status,
            ).subquery()
        )

        return self.db.execute(statement).scalar_one()

    def iter_results(
        self,
        experiment_id: uuid.UUID,
        experiment_model_id: uuid.UUID | None = None,
        status: JobStatus | None = None,
    ) -> Iterator[list]:
        """Yield all matching rows in batches, for export."""

        statement = self._results_query(
            experiment_id,
            experiment_model_id,
            status,
        ).order_by(
            TestCase.position,
            ExperimentModel.model_name,
            EvaluationJob.id,
        )

        offset = 0

        while True:

            batch = list(
                self.db.execute(
                    statement.limit(EXPORT_BATCH_SIZE).offset(offset)
                )
            )

            if not batch:
                return

            yield batch

            offset += len(batch)

    def scores_for_jobs(
        self,
        job_ids: list[uuid.UUID],
    ) -> list[EvaluationScore]:

        if not job_ids:
            return []

        return list(
            self.db.scalars(
                select(EvaluationScore).where(
                    EvaluationScore.job_id.in_(job_ids)
                )
            )
        )

    # Aggregates

    def job_counts(
        self,
        experiment_id: uuid.UUID,
        group_by_model: bool,
    ) -> list:

        columns = [EvaluationJob.status, func.count().label("count")]

        if group_by_model:
            columns.insert(0, EvaluationJob.experiment_model_id)

        statement = (
            select(*columns)
            .where(EvaluationJob.experiment_id == experiment_id)
            .group_by(*columns[:-1])
        )

        return list(self.db.execute(statement))

    def result_aggregates(
        self,
        experiment_id: uuid.UUID,
        group_by_model: bool,
    ) -> list:

        latency = EvaluationResult.latency_ms

        columns = [
            func.count().label("results"),
            func.avg(latency).label("latency_mean"),
            func.percentile_cont(0.5).within_group(latency).label("latency_p50"),
            func.percentile_cont(0.95).within_group(latency).label("latency_p95"),
            func.sum(EvaluationResult.input_tokens).label("input_total"),
            func.sum(EvaluationResult.output_tokens).label("output_total"),
            func.avg(EvaluationResult.input_tokens).label("input_mean"),
            func.avg(EvaluationResult.output_tokens).label("output_mean"),
            func.sum(EvaluationResult.cost_usd).label("cost_total"),
            func.avg(EvaluationResult.cost_usd).label("cost_mean"),
            func.count(EvaluationResult.cost_usd).label("cost_known"),
        ]

        statement = select(*columns).where(
            EvaluationResult.experiment_id == experiment_id
        )

        if group_by_model:
            statement = statement.add_columns(
                EvaluationResult.experiment_model_id
            ).group_by(EvaluationResult.experiment_model_id)

        return list(self.db.execute(statement))

    def score_aggregates(
        self,
        experiment_id: uuid.UUID,
        group_by_model: bool,
    ) -> list:

        columns = [
            EvaluationScore.metric,
            func.avg(EvaluationScore.score).label("mean"),
            func.min(EvaluationScore.score).label("min"),
            func.max(EvaluationScore.score).label("max"),
            func.count(EvaluationScore.score).label("scored"),
            func.count(EvaluationScore.error_code).label("errors"),
        ]

        group = [EvaluationScore.metric]

        if group_by_model:
            columns.insert(0, EvaluationScore.experiment_model_id)
            group.insert(0, EvaluationScore.experiment_model_id)

        statement = (
            select(*columns)
            .where(EvaluationScore.experiment_id == experiment_id)
            .group_by(*group)
        )

        return list(self.db.execute(statement))

    def model_snapshots(
        self,
        experiment_id: uuid.UUID,
    ) -> list[ExperimentModel]:

        return list(
            self.db.scalars(
                select(ExperimentModel)
                .where(ExperimentModel.experiment_id == experiment_id)
                .order_by(ExperimentModel.model_name, ExperimentModel.id)
            )
        )
