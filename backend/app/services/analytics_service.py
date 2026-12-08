"""Experiment results, summaries and CSV export (Module 9)."""

import csv
import io
import uuid

from collections import defaultdict
from collections.abc import Iterator
from decimal import Decimal

from sqlalchemy.orm import Session

from app.constants.experiment import (
    EvaluationMetric,
    ExperimentStatus,
    is_terminal_status,
)
from app.constants.job import JobStatus
from app.core.exceptions import ResourceNotFoundError
from app.models.experiment import Experiment
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.experiment_repository import ExperimentRepository
from app.schemas.analytics import (
    AggregateSummary,
    CostSummary,
    ExperimentSummaryResponse,
    JobCounts,
    LatencySummary,
    MetricScoreView,
    MetricSummary,
    ModelSummary,
    ResultItem,
    ResultListResponse,
    TokenSummary,
)


# Spreadsheet applications execute cells starting with these characters.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

EXPORT_COLUMNS = [
    "job_id",
    "job_status",
    "attempt_count",
    "last_error_code",
    "model_name",
    "provider",
    "model_identifier",
    "test_case_position",
    "input",
    "expected_output",
    "response_text",
    "finish_reason",
    "input_tokens",
    "output_tokens",
    "latency_ms",
    "cost_usd",
]


def csv_safe(value) -> str:
    """Render a CSV cell, neutralizing spreadsheet formula injection."""

    if value is None:
        return ""

    text = str(value)

    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text

    return text


class AnalyticsService:

    def __init__(self, db: Session) -> None:

        self.db = db
        self.repository = AnalyticsRepository(db)
        self.experiments = ExperimentRepository(db)

    def _experiment(self, experiment_id: uuid.UUID) -> Experiment:

        experiment = self.experiments.get_by_id(experiment_id)

        if experiment is None:
            raise ResourceNotFoundError("Experiment not found")

        return experiment

    # Results

    def list_results(
        self,
        experiment_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
        experiment_model_id: uuid.UUID | None = None,
        status: JobStatus | None = None,
    ) -> ResultListResponse:

        experiment = self._experiment(experiment_id)

        rows = self.repository.list_results(
            experiment.id,
            limit=limit,
            offset=offset,
            experiment_model_id=experiment_model_id,
            status=status,
        )

        total = self.repository.count_results(
            experiment.id,
            experiment_model_id=experiment_model_id,
            status=status,
        )

        scores = self._scores_by_job([row.job_id for row in rows])

        return ResultListResponse(
            items=[
                ResultItem(
                    **row._asdict(),
                    scores=scores.get(row.job_id, {}),
                )
                for row in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    def _scores_by_job(
        self,
        job_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, dict[str, MetricScoreView]]:

        grouped: dict[uuid.UUID, dict[str, MetricScoreView]] = defaultdict(dict)

        for score in self.repository.scores_for_jobs(job_ids):
            grouped[score.job_id][score.metric] = MetricScoreView(
                score=score.score,
                error_code=score.error_code,
                details=score.details,
            )

        return grouped

    # Summary

    def summary(
        self,
        experiment_id: uuid.UUID,
    ) -> ExperimentSummaryResponse:

        experiment = self._experiment(experiment_id)
        status = ExperimentStatus(experiment.status)
        metrics = [EvaluationMetric(metric) for metric in experiment.metrics]
        primary = metrics[0]

        overall = self._aggregate(
            jobs=self.repository.job_counts(experiment.id, False),
            results=self.repository.result_aggregates(experiment.id, False),
            scores=self.repository.score_aggregates(experiment.id, False),
            metrics=metrics,
        )

        jobs_by_model = _group(self.repository.job_counts(experiment.id, True))
        results_by_model = _group(
            self.repository.result_aggregates(experiment.id, True)
        )
        scores_by_model = _group(
            self.repository.score_aggregates(experiment.id, True)
        )

        models = []

        for snapshot in self.repository.model_snapshots(experiment.id):

            aggregate = self._aggregate(
                jobs=jobs_by_model.get(snapshot.id, []),
                results=results_by_model.get(snapshot.id, []),
                scores=scores_by_model.get(snapshot.id, []),
                metrics=metrics,
            )

            models.append(
                ModelSummary(
                    **aggregate.model_dump(),
                    experiment_model_id=snapshot.id,
                    model_name=snapshot.model_name,
                    provider=snapshot.provider,
                    model_identifier=snapshot.model_identifier,
                    rank=None,
                )
            )

        _assign_ranks(models, primary)

        return ExperimentSummaryResponse(
            experiment_id=experiment.id,
            experiment_status=status,
            is_final=is_terminal_status(status),
            primary_metric=primary,
            selected_metrics=metrics,
            overall=overall,
            models=sorted(
                models,
                key=lambda model: (
                    model.rank is None,
                    model.rank or 0,
                    model.model_name,
                ),
            ),
        )

    @staticmethod
    def _aggregate(jobs, results, scores, metrics) -> AggregateSummary:

        counts = JobCounts()

        for row in jobs:
            setattr(counts, row.status, row.count)
            counts.total += row.count

        result = results[0] if results else None
        has_results = result is not None and result.results > 0

        score_rows = {row.metric: row for row in scores}

        metric_summaries = []

        for metric in metrics:

            row = score_rows.get(metric.value)

            metric_summaries.append(
                MetricSummary(
                    metric=metric,
                    mean=_float(row.mean) if row else None,
                    min=_float(row.min) if row else None,
                    max=_float(row.max) if row else None,
                    scored=row.scored if row else 0,
                    errors=row.errors if row else 0,
                )
            )

        return AggregateSummary(
            jobs=counts,
            results=result.results if has_results else 0,
            metrics=metric_summaries,
            latency=LatencySummary(
                mean_ms=_float(result.latency_mean) if has_results else None,
                p50_ms=_float(result.latency_p50) if has_results else None,
                p95_ms=_float(result.latency_p95) if has_results else None,
            ),
            tokens=TokenSummary(
                input_total=_int(result.input_total) if has_results else None,
                output_total=_int(result.output_total) if has_results else None,
                input_mean=_float(result.input_mean) if has_results else None,
                output_mean=_float(result.output_mean) if has_results else None,
            ),
            cost=CostSummary(
                total_usd=_decimal(result.cost_total) if has_results else None,
                mean_usd=_decimal(result.cost_mean) if has_results else None,
                known_cost_results=result.cost_known if has_results else 0,
            ),
        )

    # Export

    def export_csv(
        self,
        experiment_id: uuid.UUID,
        experiment_model_id: uuid.UUID | None = None,
        status: JobStatus | None = None,
    ) -> Iterator[str]:
        """Stream CSV text: one row per job, plus score/error per metric."""

        experiment = self._experiment(experiment_id)
        metrics = [EvaluationMetric(metric).value for metric in experiment.metrics]

        header = EXPORT_COLUMNS + [
            column
            for metric in metrics
            for column in (f"score_{metric}", f"error_{metric}")
        ]

        yield _csv_line(header)

        for batch in self.repository.iter_results(
            experiment.id,
            experiment_model_id=experiment_model_id,
            status=status,
        ):

            scores = self._scores_by_job([row.job_id for row in batch])

            for row in batch:

                values = row._asdict()
                job_scores = scores.get(row.job_id, {})

                cells = [values[column] for column in EXPORT_COLUMNS]

                for metric in metrics:
                    view = job_scores.get(metric)
                    cells.append(view.score if view else None)
                    cells.append(view.error_code if view else None)

                yield _csv_line(cells)


def _csv_line(cells) -> str:

    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\r\n").writerow(
        [csv_safe(cell) for cell in cells]
    )

    return buffer.getvalue()


def _group(rows) -> dict:

    grouped = defaultdict(list)

    for row in rows:
        grouped[row.experiment_model_id].append(row)

    return grouped


def _assign_ranks(models: list[ModelSummary], primary: EvaluationMetric) -> None:
    """Rank by mean primary-metric score (descending); ties share a rank."""

    def primary_mean(model: ModelSummary) -> float | None:
        for summary in model.metrics:
            if summary.metric == primary:
                return summary.mean
        return None

    scored = sorted(
        (model for model in models if primary_mean(model) is not None),
        key=lambda model: -primary_mean(model),
    )

    previous = None
    rank = 0

    for position, model in enumerate(scored, start=1):

        mean = primary_mean(model)

        if mean != previous:
            rank = position
            previous = mean

        model.rank = rank


def _float(value) -> float | None:
    return None if value is None else float(value)


def _int(value) -> int | None:
    return None if value is None else int(value)


def _decimal(value) -> Decimal | None:
    return None if value is None else Decimal(value)
