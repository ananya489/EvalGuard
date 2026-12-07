import uuid

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.experiment_model import ExperimentModel


class ExperimentModelRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    def bulk_create(
        self,
        models: list[ExperimentModel],
    ) -> list[ExperimentModel]:

        self.db.add_all(models)
        self.db.flush()

        return models

    def get_by_id(
        self,
        experiment_model_id: uuid.UUID,
    ) -> ExperimentModel | None:

        return self.db.get(
            ExperimentModel,
            experiment_model_id,
        )

    def list_by_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> list[ExperimentModel]:

        statement = (
            select(ExperimentModel)
            .where(
                ExperimentModel.experiment_id
                == experiment_id
            )
            .order_by(
                ExperimentModel.created_at.asc(),
                ExperimentModel.id.asc(),
            )
        )

        return list(
            self.db.scalars(statement).all()
        )

    def count_by_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(ExperimentModel)
            .where(
                ExperimentModel.experiment_id
                == experiment_id
            )
        )

        return self.db.execute(statement).scalar_one()