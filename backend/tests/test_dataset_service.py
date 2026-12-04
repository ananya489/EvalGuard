import json

from uuid import uuid4
from unittest.mock import patch

import pytest

from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import (
    ResourceNotFoundError,
    ConflictError,
    DatasetValidationError,
)

from app.schemas.project import ProjectCreate
from app.schemas.dataset import DatasetCreate, DatasetUpdate

from app.services.project_service import ProjectService
from app.services.dataset_service import DatasetService


CSV_CONTENT = (
    b"input,expected_output\n"
    b"What is TCP?,Transmission Control Protocol\n"
)

JSON_CONTENT = (
    b'[{"input":"What is TCP?",'
    b'"expected_output":"Transmission Control Protocol"}]'
)


@pytest.fixture
def dataset_service(db_session):
    return DatasetService(db_session)


@pytest.fixture
def project(db_session):

    return ProjectService(db_session).create_project(
        ProjectCreate(name="Dataset Test Project")
    )


@pytest.fixture
def dataset(dataset_service, project):

    return dataset_service.create_dataset(
        project_id=project.id,
        data=DatasetCreate(
            name="Networking Dataset",
            description="Integration testing"
        )
    )


def test_create_dataset(dataset, project):

    assert dataset.id is not None
    assert dataset.project_id == project.id
    assert dataset.name == "Networking Dataset"


def test_get_dataset(dataset_service, dataset):

    result = dataset_service.get_dataset(dataset.id)

    assert result.id == dataset.id


def test_missing_dataset(dataset_service):

    with pytest.raises(ResourceNotFoundError):

        dataset_service.get_dataset(uuid4())


def test_create_dataset_missing_project(dataset_service):

    with pytest.raises(ResourceNotFoundError):

        dataset_service.create_dataset(
            project_id=uuid4(),
            data=DatasetCreate(name="Test Dataset")
        )


def test_list_datasets(dataset_service, dataset, project):

    result = dataset_service.list_datasets(project.id)

    assert result["total"] == 1
    assert result["items"][0].id == dataset.id


def test_update_dataset(dataset_service, dataset):

    result = dataset_service.update_dataset(
        dataset_id=dataset.id,
        data=DatasetUpdate(name="Updated Dataset")
    )

    assert result.name == "Updated Dataset"


def test_delete_empty_dataset(dataset_service, dataset):

    dataset_id = dataset.id

    dataset_service.delete_dataset(dataset_id)

    with pytest.raises(ResourceNotFoundError):

        dataset_service.get_dataset(dataset_id)


def test_upload_first_version(dataset_service, dataset):

    version = dataset_service.upload_version(
        dataset_id=dataset.id,
        filename="dataset.csv",
        content=CSV_CONTENT
    )

    assert version.version_number == 1
    assert version.test_case_count == 1
    assert len(version.checksum) == 64


def test_duplicate_upload(dataset_service, dataset):

    dataset_service.upload_version(
        dataset.id,
        "dataset.csv",
        CSV_CONTENT
    )

    with pytest.raises(ConflictError):

        dataset_service.upload_version(
            dataset.id,
            "dataset.json",
            JSON_CONTENT
        )

    result = dataset_service.list_versions(dataset.id)

    assert result["total"] == 1


def test_create_second_version(dataset_service, dataset):

    version1 = dataset_service.upload_version(
        dataset.id,
        "dataset.csv",
        CSV_CONTENT
    )

    version2 = dataset_service.upload_version(
        dataset.id,
        "modified.csv",
        b"input,expected_output\nQuestion,New Answer\n"
    )

    assert version1.version_number == 1
    assert version2.version_number == 2
    assert version1.checksum != version2.checksum


def test_invalid_upload(dataset_service, dataset):

    with pytest.raises(DatasetValidationError):

        dataset_service.upload_version(
            dataset.id,
            "invalid.json",
            b'[{"input":"","expected_output":"Answer"}]'
        )

    assert dataset_service.list_versions(
        dataset.id
    )["total"] == 0


def test_metadata_persistence(dataset_service, dataset):

    content = json.dumps([
        {
            "input": "Question",
            "expected_output": "Answer",
            "metadata": {
                "difficulty": "easy"
            }
        }
    ]).encode("utf-8")

    version = dataset_service.upload_version(
        dataset.id,
        "dataset.json",
        content
    )

    result = dataset_service.list_test_cases(
        dataset.id,
        version.id
    )

    assert result["total"] == 1

    assert result["items"][0].metadata_ == {
        "difficulty": "easy"
    }


def test_protected_dataset_deletion(
    dataset_service,
    dataset
):

    dataset_service.upload_version(
        dataset.id,
        "dataset.csv",
        CSV_CONTENT
    )

    with pytest.raises(ConflictError):

        dataset_service.delete_dataset(dataset.id)


def test_version_parent_validation(
    dataset_service,
    dataset,
    project
):

    version = dataset_service.upload_version(
        dataset.id,
        "dataset.csv",
        CSV_CONTENT
    )

    another_dataset = dataset_service.create_dataset(
        project.id,
        DatasetCreate(name="Another Dataset")
    )

    with pytest.raises(ResourceNotFoundError):

        dataset_service.get_version(
            another_dataset.id,
            version.id
        )


def test_upload_transaction_rollback(
    dataset_service,
    dataset
):

    original_bulk_create = (
        dataset_service.test_case_repo.bulk_create
    )

    def failing_insert(*args, **kwargs):

        original_bulk_create(*args, **kwargs)

        raise SQLAlchemyError(
            "Simulated database failure"
        )

    with patch.object(
        dataset_service.test_case_repo,
        "bulk_create",
        side_effect=failing_insert
    ):

        with pytest.raises(SQLAlchemyError):

            dataset_service.upload_version(
                dataset.id,
                "dataset.csv",
                CSV_CONTENT
            )

    assert dataset_service.list_versions(
        dataset.id
    )["total"] == 0

    # Verify that the service recovers after rollback.

    version = dataset_service.upload_version(
        dataset.id,
        "dataset.csv",
        CSV_CONTENT
    )

    assert version.version_number == 1
    assert version.test_case_count == 1