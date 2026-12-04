import uuid

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.dataset_version import DatasetVersion


class DatasetVersionRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        dataset_id: uuid.UUID,
        version_number: int,
        source_format: str,
        checksum: str,
        test_case_count: int,
        notes: str | None = None,
    ) -> DatasetVersion:

        version = DatasetVersion(
            dataset_id=dataset_id,
            version_number=version_number,
            source_format=source_format,
            checksum=checksum,
            test_case_count=test_case_count,
            notes=notes,
        )

        self.db.add(version)
        self.db.flush()
        self.db.refresh(version)

        return version

    def get_by_id(
        self,
        version_id: uuid.UUID,
    ) -> DatasetVersion | None:

        return self.db.get(
            DatasetVersion,
            version_id,
        )

    def get_latest(
        self,
        dataset_id: uuid.UUID,
    ) -> DatasetVersion | None:

        statement = (
            select(DatasetVersion)
            .where(
                DatasetVersion.dataset_id == dataset_id
            )
            .order_by(
                DatasetVersion.version_number.desc()
            )
            .limit(1)
        )

        return self.db.scalar(statement)

    def get_next_version_number(
        self,
        dataset_id: uuid.UUID,
    ) -> int:

        latest_version = self.get_latest(dataset_id)

        if latest_version is None:
            return 1

        return latest_version.version_number + 1

    def get_by_checksum(
        self,
        dataset_id: uuid.UUID,
        checksum: str,
    ) -> DatasetVersion | None:

        statement = (
            select(DatasetVersion)
            .where(
                DatasetVersion.dataset_id == dataset_id,
                DatasetVersion.checksum == checksum,
            )
            .order_by(
                DatasetVersion.version_number.desc()
            )
            .limit(1)
        )

        return self.db.scalar(statement)

    def get_all_by_dataset(
        self,
        dataset_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
    ) -> list[DatasetVersion]:

        statement = (
            select(DatasetVersion)
            .where(
                DatasetVersion.dataset_id == dataset_id
            )
            .order_by(
                DatasetVersion.version_number.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return list(
            self.db.scalars(statement).all()
        )

    def count_by_dataset(
        self,
        dataset_id: uuid.UUID,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(DatasetVersion)
            .where(
                DatasetVersion.dataset_id == dataset_id
            )
        )

        return self.db.scalar(statement) or 0