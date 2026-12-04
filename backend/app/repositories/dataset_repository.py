import uuid

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.dataset import Dataset
from app.schemas.dataset import DatasetCreate, DatasetUpdate


class DatasetRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        project_id: uuid.UUID,
        data: DatasetCreate,
    ) -> Dataset:

        dataset = Dataset(
            project_id=project_id,
            **data.model_dump(),
        )

        self.db.add(dataset)
        self.db.flush()
        self.db.refresh(dataset)

        return dataset

    def get_by_id(
        self,
        dataset_id: uuid.UUID,
    ) -> Dataset | None:

        return self.db.get(Dataset, dataset_id)

    def get_for_update(
        self,
        dataset_id: uuid.UUID,
    ) -> Dataset | None:

        statement = (
            select(Dataset)
            .where(Dataset.id == dataset_id)
            .with_for_update()
        )

        return self.db.scalar(statement)

    def get_all_by_project(
        self,
        project_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
    ) -> list[Dataset]:

        statement = (
            select(Dataset)
            .where(Dataset.project_id == project_id)
            .order_by(
                Dataset.created_at.desc(),
                Dataset.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def count_by_project(
        self,
        project_id: uuid.UUID,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(Dataset)
            .where(Dataset.project_id == project_id)
        )

        return self.db.scalar(statement) or 0

    def update(
        self,
        dataset: Dataset,
        data: DatasetUpdate,
    ) -> Dataset:

        update_data = data.model_dump(
            exclude_unset=True
        )

        for field, value in update_data.items():
            setattr(dataset, field, value)

        self.db.flush()
        self.db.refresh(dataset)

        return dataset

    def delete(
        self,
        dataset: Dataset,
    ) -> None:

        self.db.delete(dataset)
        self.db.flush()