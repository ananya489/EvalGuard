from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.test_case import TestCase as TestCaseModel
from app.models.test_case import TestCase as DatasetCase
from app.schemas.project import ProjectCreate
from app.schemas.dataset import DatasetCreate

from app.services.project_service import ProjectService
from app.services.dataset_service import DatasetService

from app.core.exceptions import ConflictError


CSV_A = (
    b"input,expected_output\n"
    b"Question A,Answer A\n"
)

CSV_B = (
    b"input,expected_output\n"
    b"Question B,Answer B\n"
)


@pytest.fixture
def committed_dataset(test_engine):

    # Use the existing protected test database.
    # Commit records so independent sessions can see them.

    with Session(
        test_engine,
        expire_on_commit=False
    ) as db:

        project = ProjectService(db).create_project(
            ProjectCreate(
                name="Concurrency Test Project"
            )
        )

        project_id = project.id

        try:

            dataset = DatasetService(db).create_dataset(
                project_id=project_id,
                data=DatasetCreate(
                    name="Concurrency Dataset"
                )
            )

            yield dataset.id

        finally:

            db.rollback()

            dataset_ids = select(Dataset.id).where(
                Dataset.project_id == project_id
            )

            version_ids = select(
                DatasetVersion.id
            ).where(
                DatasetVersion.dataset_id.in_(
                    dataset_ids
                )
            )

            db.execute(
                delete(TestCaseModel).where(
                    TestCaseModel.dataset_version_id.in_(
                        version_ids
                    )
                )
            )

            db.execute(
                delete(DatasetVersion).where(
                    DatasetVersion.dataset_id.in_(
                        dataset_ids
                    )
                )
            )

            db.execute(
                delete(Dataset).where(
                    Dataset.project_id == project_id
                )
            )

            db.execute(
                delete(Project).where(
                    Project.id == project_id
                )
            )

            db.commit()


def run_concurrent_uploads(
    test_engine,
    dataset_id,
    contents
):

    barrier = Barrier(2)

    def upload(content):

        # Each worker receives its own database session.

        with Session(
            test_engine,
            expire_on_commit=False
        ) as db:

            db.execute(
                text("SET LOCAL lock_timeout = '5s'")
            )

            db.execute(
                text("SET LOCAL statement_timeout = '10s'")
            )

            service = DatasetService(db)

            barrier.wait(timeout=10)

            try:

                version = service.upload_version(
                    dataset_id=dataset_id,
                    filename="dataset.csv",
                    content=content
                )

                return (
                    "created",
                    version.version_number
                )

            except ConflictError:

                return ("duplicate", None)

    with ThreadPoolExecutor(max_workers=2) as executor:

        futures = [
            executor.submit(upload, content)
            for content in contents
        ]

        return [
            future.result(timeout=30)
            for future in futures
        ]


def test_concurrent_distinct_uploads(
    test_engine,
    committed_dataset
):

    results = run_concurrent_uploads(
        test_engine,
        committed_dataset,
        [CSV_A, CSV_B]
    )

    assert all(
        result[0] == "created"
        for result in results
    )

    version_numbers = sorted(
        result[1]
        for result in results
    )

    assert version_numbers == [1, 2]

    with Session(test_engine) as db:

        service = DatasetService(db)

        versions = service.list_versions(
            committed_dataset
        )

        assert versions["total"] == 2

        for version in versions["items"]:

            cases = service.list_test_cases(
                committed_dataset,
                version.id
            )

            assert cases["total"] == 1


def test_concurrent_duplicate_uploads(
    test_engine,
    committed_dataset
):

    results = run_concurrent_uploads(
        test_engine,
        committed_dataset,
        [CSV_A, CSV_A]
    )

    statuses = sorted(
        result[0]
        for result in results
    )

    assert statuses == [
        "created",
        "duplicate"
    ]

    with Session(test_engine) as db:

        service = DatasetService(db)

        versions = service.list_versions(
            committed_dataset
        )

        assert versions["total"] == 1

        assert (
            versions["items"][0].version_number == 1
        )