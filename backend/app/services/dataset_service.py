import uuid
import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.services.activity import record_event
from app.core.exceptions import (
    ResourceNotFoundError,
    ConflictError,
)

from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.test_case import TestCase

from app.schemas.dataset import (
    DatasetCreate,
    DatasetUpdate,
)

from app.repositories.project_repository import (
    ProjectRepository,
)
from app.repositories.dataset_repository import (
    DatasetRepository,
)
from app.repositories.dataset_version_repository import (
    DatasetVersionRepository,
)
from app.repositories.test_case_repository import (
    TestCaseRepository,
)

from app.datasets.parsers import parse_dataset

from app.datasets.validators import (
    validate_file_size,
    validate_test_cases,
)

from app.datasets.checksum import (
    generate_dataset_checksum,
)


logger = logging.getLogger(__name__)


class DatasetService:

    def __init__(self, db: Session):

        self.db = db

        self.project_repo = ProjectRepository(db)
        self.dataset_repo = DatasetRepository(db)
        self.version_repo = DatasetVersionRepository(db)
        self.test_case_repo = TestCaseRepository(db)

    # ---------------------------------
    # Project verification
    # ---------------------------------

    def ensure_project_exists(
        self,
        project_id: uuid.UUID,
    ) -> None:

        project = self.project_repo.get_by_id(
            project_id
        )

        if project is None:
            raise ResourceNotFoundError(
                f"Project with ID {project_id} not found"
            )

    # ---------------------------------
    # Create dataset
    # ---------------------------------

    def create_dataset(
        self,
        project_id: uuid.UUID,
        data: DatasetCreate,
    ) -> Dataset:

        try:

            self.ensure_project_exists(project_id)

            dataset = self.dataset_repo.create(
                project_id=project_id,
                data=data,
            )

            record_event(
                self.db, event_type="dataset", action="created",
                resource_type="dataset", resource_id=dataset.id,
                project_id=project_id,
                message=f'Dataset "{dataset.name}" created',
            )

            self.db.commit()

            return dataset

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------
    # Get dataset
    # ---------------------------------

    def get_dataset(
        self,
        dataset_id: uuid.UUID,
    ) -> Dataset:

        dataset = self.dataset_repo.get_by_id(
            dataset_id
        )

        if dataset is None:
            raise ResourceNotFoundError(
                f"Dataset with ID {dataset_id} not found"
            )

        return dataset

    # ---------------------------------
    # List datasets
    # ---------------------------------

    def list_datasets(
        self,
        project_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
    ) -> dict:

        self.ensure_project_exists(project_id)

        datasets = self.dataset_repo.get_all_by_project(
            project_id=project_id,
            limit=limit,
            offset=offset,
        )

        total = self.dataset_repo.count_by_project(
            project_id
        )

        return {
            "items": datasets,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    # ---------------------------------
    # Update dataset
    # ---------------------------------

    def update_dataset(
        self,
        dataset_id: uuid.UUID,
        data: DatasetUpdate,
    ) -> Dataset:

        try:

            dataset = self.get_dataset(dataset_id)

            updated_dataset = self.dataset_repo.update(
                dataset=dataset,
                data=data,
            )

            record_event(
                self.db, event_type="dataset", action="updated",
                resource_type="dataset", resource_id=dataset_id,
                project_id=updated_dataset.project_id,
                message=f'Dataset "{updated_dataset.name}" updated',
                details={"fields": sorted(data.model_dump(exclude_unset=True))},
            )

            self.db.commit()

            return updated_dataset

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------
    # Delete dataset
    # ---------------------------------

    def delete_dataset(
        self,
        dataset_id: uuid.UUID,
    ) -> None:

        try:

            dataset = self.dataset_repo.get_for_update(
                dataset_id
            )

            if dataset is None:
                raise ResourceNotFoundError(
                    f"Dataset with ID {dataset_id} not found"
                )

            version_count = (
                self.version_repo.count_by_dataset(
                    dataset_id
                )
            )

            if version_count > 0:
                raise ConflictError(
                    "Cannot delete a dataset containing versions"
                )

            record_event(
                self.db, event_type="dataset", action="deleted",
                resource_type="dataset", resource_id=dataset.id,
                project_id=dataset.project_id,
                message=f'Dataset "{dataset.name}" deleted',
            )

            self.dataset_repo.delete(dataset)

            self.db.commit()

        except IntegrityError as exc:

            self.db.rollback()

            raise ConflictError(
                "Dataset is referenced by other records"
            ) from exc

        except Exception:

            self.db.rollback()
            raise

    # ---------------------------------
    # Upload dataset version
    # ---------------------------------

    def upload_version(
        self,
        dataset_id: uuid.UUID,
        filename: str,
        content: bytes,
        notes: str | None = None,
    ) -> DatasetVersion:

        try:

            # 1. Validate file size

            validate_file_size(content)

            # 2. Parse uploaded file

            source_format, records = parse_dataset(
                filename,
                content,
            )

            # 3. Validate test cases

            test_cases = validate_test_cases(records)

            # 4. Generate normalized checksum

            checksum = generate_dataset_checksum(
                test_cases
            )

            # 5. Acquire database row lock

            dataset = self.dataset_repo.get_for_update(
                dataset_id
            )

            if dataset is None:
                raise ResourceNotFoundError(
                    f"Dataset with ID {dataset_id} not found"
                )

            # 6. Check for duplicate content

            existing_version = (
                self.version_repo.get_by_checksum(
                    dataset_id=dataset_id,
                    checksum=checksum,
                )
            )

            if existing_version is not None:

                raise ConflictError(
                    "Identical dataset content already "
                    f"exists in version "
                    f"{existing_version.version_number}"
                )

            # 7. Calculate next version

            version_number = (
                self.version_repo.get_next_version_number(
                    dataset_id
                )
            )

            # 8. Create dataset version

            version = self.version_repo.create(
                dataset_id=dataset_id,
                version_number=version_number,
                source_format=source_format,
                checksum=checksum,
                test_case_count=len(test_cases),
                notes=notes,
            )

            # 9. Bulk insert test cases

            inserted_count = (
                self.test_case_repo.bulk_create(
                    dataset_version_id=version.id,
                    test_cases=test_cases,
                )
            )

            # 10. Verify insertion count

            if inserted_count != len(test_cases):

                raise RuntimeError(
                    "Test case insertion count mismatch"
                )

            record_event(
                self.db, event_type="dataset", action="version_uploaded",
                resource_type="dataset_version", resource_id=version.id,
                project_id=dataset.project_id,
                message=(
                    f'Dataset "{dataset.name}" version {version_number} '
                    f"uploaded ({inserted_count} test cases)"
                ),
                details={
                    "dataset_id": str(dataset_id),
                    "version_number": version_number,
                    "test_case_count": inserted_count,
                    "source_format": source_format,
                },
            )

            # 11. Commit complete transaction

            self.db.commit()

            logger.info(
                "Dataset version created: dataset=%s "
                "version=%s cases=%s",
                dataset_id,
                version_number,
                inserted_count,
            )

            return version

        except Exception:

            self.db.rollback()
            raise

    # ---------------------------------
    # Get dataset version
    # ---------------------------------

    def get_version(
        self,
        dataset_id: uuid.UUID,
        version_id: uuid.UUID,
    ) -> DatasetVersion:

        self.get_dataset(dataset_id)

        version = self.version_repo.get_by_id(
            version_id
        )

        if (
            version is None
            or version.dataset_id != dataset_id
        ):

            raise ResourceNotFoundError(
                f"Dataset version {version_id} not found"
            )

        return version

    # ---------------------------------
    # List dataset versions
    # ---------------------------------

    def list_versions(
        self,
        dataset_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
    ) -> dict:

        self.get_dataset(dataset_id)

        versions = self.version_repo.get_all_by_dataset(
            dataset_id=dataset_id,
            limit=limit,
            offset=offset,
        )

        total = self.version_repo.count_by_dataset(
            dataset_id
        )

        return {
            "items": versions,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    # ---------------------------------
    # Get test cases
    # ---------------------------------

    def list_test_cases(
        self,
        dataset_id: uuid.UUID,
        version_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> dict:

        self.get_version(
            dataset_id=dataset_id,
            version_id=version_id,
        )

        cases = self.test_case_repo.get_all_by_version(
            dataset_version_id=version_id,
            limit=limit,
            offset=offset,
        )

        total = self.test_case_repo.count_by_version(
            version_id
        )

        return {
            "items": cases,
            "total": total,
            "limit": limit,
            "offset": offset,
        }