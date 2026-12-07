import uuid

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.experiment import Experiment
from app.constants.experiment import ExperimentStatus
from app.schemas.experiment import ExperimentUpdate


class ExperimentRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, experiment: Experiment) -> Experiment:

        self.db.add(experiment)
        self.db.flush()
        self.db.refresh(experiment)

        return experiment

    def get_by_id(
        self,
        experiment_id: uuid.UUID,
    ) -> Experiment | None:

        return self.db.get(Experiment, experiment_id)

    def get_for_update(
        self,
        experiment_id: uuid.UUID,
    ) -> Experiment | None:

        statement = (
            select(Experiment)
            .where(Experiment.id == experiment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(
            statement
        ).scalar_one_or_none()

    def list(
        self,
        project_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
        status: ExperimentStatus | None = None,
    ) -> list[Experiment]:

        statement = select(Experiment).where(
            Experiment.project_id == project_id
        )

        if status is not None:
            statement = statement.where(
                Experiment.status == status.value
            )

        statement = (
            statement
            .order_by(
                Experiment.created_at.desc(),
                Experiment.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())

    def count(
        self,
        project_id: uuid.UUID,
        status: ExperimentStatus | None = None,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(Experiment)
            .where(Experiment.project_id == project_id)
        )

        if status is not None:
            statement = statement.where(
                Experiment.status == status.value
            )

        return self.db.execute(statement).scalar_one()

    def update(
        self,
        experiment: Experiment,
        data: ExperimentUpdate,
    ) -> Experiment:

        update_data = data.model_dump(
            exclude_unset=True
        )

        for field, value in update_data.items():
            setattr(experiment, field, value)

        self.db.flush()
        self.db.refresh(experiment)

        return experiment

    def delete(self, experiment: Experiment) -> None:

        self.db.delete(experiment)
        self.db.flush()