"""Activity feed and per-project experiment history (Module 11)."""

import uuid

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants.experiment import EvaluationMetric, ExperimentStatus
from app.core.exceptions import ResourceNotFoundError
from app.models.experiment import Experiment
from app.models.project import Project
from app.repositories.activity_repository import ActivityRepository
from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.activity import (
    ActivityEventResponse,
    ActivityEventType,
    ActivityListResponse,
    ActivitySeverity,
    HistoryItem,
    ProjectHistoryResponse,
)


class TrackingService:

    def __init__(self, db: Session) -> None:

        self.db = db
        self.activity = ActivityRepository(db)
        self.analytics = AnalyticsRepository(db)

    def list_activity(
        self,
        limit: int = 20,
        offset: int = 0,
        project_id: uuid.UUID | None = None,
        experiment_id: uuid.UUID | None = None,
        event_type: ActivityEventType | None = None,
        severity: ActivitySeverity | None = None,
    ) -> ActivityListResponse:

        filters = dict(
            project_id=project_id,
            experiment_id=experiment_id,
            event_type=event_type.value if event_type else None,
            severity=severity.value if severity else None,
        )

        return ActivityListResponse(
            items=[
                ActivityEventResponse.model_validate(event)
                for event in self.activity.list(limit=limit, offset=offset, **filters)
            ],
            total=self.activity.count(**filters),
            limit=limit,
            offset=offset,
        )

    def experiment_activity(
        self,
        experiment_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> ActivityListResponse:

        if self.db.get(Experiment, experiment_id) is None:
            raise ResourceNotFoundError("Experiment not found")

        return self.list_activity(
            limit=limit,
            offset=offset,
            experiment_id=experiment_id,
        )

    def project_history(
        self,
        project_id: uuid.UUID,
        limit: int = 20,
        dataset_version_id: uuid.UUID | None = None,
    ) -> ProjectHistoryResponse:
        """Most recent completed experiments, returned oldest first."""

        if self.db.get(Project, project_id) is None:
            raise ResourceNotFoundError("Project not found")

        statement = (
            select(Experiment)
            .where(
                Experiment.project_id == project_id,
                Experiment.status == ExperimentStatus.COMPLETED.value,
            )
            .order_by(Experiment.completed_at.desc(), Experiment.id.desc())
            .limit(limit)
        )

        if dataset_version_id is not None:
            statement = statement.where(
                Experiment.dataset_version_id == dataset_version_id
            )

        experiments = list(reversed(list(self.db.scalars(statement))))

        return ProjectHistoryResponse(
            project_id=project_id,
            items=[self._history_item(experiment) for experiment in experiments],
        )

    def _history_item(self, experiment: Experiment) -> HistoryItem:

        metrics = [EvaluationMetric(metric) for metric in experiment.metrics]

        jobs = {
            row.status: row.count
            for row in self.analytics.job_counts(experiment.id, False)
        }

        results = self.analytics.result_aggregates(experiment.id, False)
        result = results[0] if results and results[0].results else None

        scores = {
            row.metric: row.mean
            for row in self.analytics.score_aggregates(experiment.id, False)
        }

        means = {
            metric: (
                float(scores[metric.value])
                if scores.get(metric.value) is not None else None
            )
            for metric in metrics
        }

        return HistoryItem(
            experiment_id=experiment.id,
            name=experiment.name,
            parent_experiment_id=experiment.parent_experiment_id,
            dataset_version_id=experiment.dataset_version_id,
            completed_at=experiment.completed_at,
            primary_metric=metrics[0],
            primary_mean=means[metrics[0]],
            metric_means=means,
            total_jobs=sum(jobs.values()),
            failed_jobs=jobs.get("failed", 0),
            results=result.results if result else 0,
            mean_latency_ms=(
                float(result.latency_mean) if result else None
            ),
            total_cost_usd=(
                Decimal(result.cost_total)
                if result and result.cost_total is not None else None
            ),
        )
