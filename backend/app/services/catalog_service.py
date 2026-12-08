"""Cross-project list endpoints (Module 15).

Each page costs a fixed number of queries, replacing the dashboard's
per-project and per-item request fan-out.
"""

import uuid

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants.experiment import ExperimentStatus
from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.evaluation_job import EvaluationJob
from app.models.experiment import Experiment
from app.models.experiment_model import ExperimentModel
from app.schemas.catalog import (
    DatasetSummary,
    DatasetSummaryList,
    ExperimentOverview,
    ExperimentOverviewList,
    ExperimentProgressBrief,
)
from app.schemas.experiment import ExperimentModelResponse, ExperimentResponse


FINISHED = ("succeeded", "failed", "cancelled")


class CatalogService:

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_datasets(
        self,
        limit: int,
        offset: int,
        project_id: uuid.UUID | None = None,
    ) -> DatasetSummaryList:

        ranked = (
            select(
                DatasetVersion.dataset_id,
                DatasetVersion.id,
                DatasetVersion.version_number,
                DatasetVersion.source_format,
                DatasetVersion.test_case_count,
                func.row_number().over(
                    partition_by=DatasetVersion.dataset_id,
                    order_by=DatasetVersion.version_number.desc(),
                ).label("rank"),
                func.count().over(partition_by=DatasetVersion.dataset_id).label("version_count"),
            )
            .subquery()
        )
        latest = select(ranked).where(ranked.c.rank == 1).subquery()

        filters = [Dataset.project_id == project_id] if project_id is not None else []

        total = self.db.execute(
            select(func.count()).select_from(Dataset).where(*filters)
        ).scalar_one()

        rows = self.db.execute(
            select(Dataset, latest)
            .outerjoin(latest, latest.c.dataset_id == Dataset.id)
            .where(*filters)
            .order_by(Dataset.created_at.desc(), Dataset.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()

        items = []
        for row in rows:
            dataset = row[0]
            items.append(
                DatasetSummary(
                    id=dataset.id,
                    project_id=dataset.project_id,
                    name=dataset.name,
                    description=dataset.description,
                    created_at=dataset.created_at,
                    updated_at=dataset.updated_at,
                    version_count=row.version_count or 0,
                    latest_version_id=row.id,
                    latest_version_number=row.version_number,
                    latest_source_format=row.source_format,
                    latest_test_case_count=row.test_case_count,
                )
            )

        return DatasetSummaryList(items=items, total=total, limit=limit, offset=offset)

    def list_experiments(
        self,
        limit: int,
        offset: int,
        project_id: uuid.UUID | None = None,
        status: ExperimentStatus | None = None,
    ) -> ExperimentOverviewList:

        filters = []
        if project_id is not None:
            filters.append(Experiment.project_id == project_id)
        if status is not None:
            filters.append(Experiment.status == status.value)

        total = self.db.execute(
            select(func.count()).select_from(Experiment).where(*filters)
        ).scalar_one()

        rows = self.db.execute(
            select(Experiment, DatasetVersion.dataset_id, DatasetVersion.version_number)
            .join(DatasetVersion, DatasetVersion.id == Experiment.dataset_version_id)
            .where(*filters)
            .order_by(Experiment.created_at.desc(), Experiment.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()

        ids = [row[0].id for row in rows]

        snapshots = defaultdict(list)
        counts: dict[uuid.UUID, dict[str, int]] = defaultdict(dict)

        if ids:
            for model in self.db.scalars(
                select(ExperimentModel)
                .where(ExperimentModel.experiment_id.in_(ids))
                .order_by(ExperimentModel.created_at, ExperimentModel.id)
            ):
                snapshots[model.experiment_id].append(ExperimentModelResponse.model_validate(model))

            for experiment_id, job_status, count in self.db.execute(
                select(EvaluationJob.experiment_id, EvaluationJob.status, func.count())
                .where(EvaluationJob.experiment_id.in_(ids))
                .group_by(EvaluationJob.experiment_id, EvaluationJob.status)
            ):
                counts[experiment_id][job_status] = count

        items = []
        for experiment, dataset_id, version_number in rows:
            jobs = counts.get(experiment.id, {})
            total_jobs = sum(jobs.values())
            finished = sum(jobs.get(s, 0) for s in FINISHED)
            items.append(
                ExperimentOverview(
                    **ExperimentResponse.model_validate(experiment).model_dump(),
                    dataset_id=dataset_id,
                    dataset_version_number=version_number,
                    models=snapshots.get(experiment.id, []),
                    progress=ExperimentProgressBrief(
                        total_jobs=total_jobs,
                        finished=finished,
                        failed=jobs.get("failed", 0),
                        progress_percent=round(finished * 100 / total_jobs, 2) if total_jobs else 0.0,
                    ),
                )
            )

        return ExperimentOverviewList(items=items, total=total, limit=limit, offset=offset)
