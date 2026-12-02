
from unittest.mock import patch
from uuid import uuid4

import pytest

from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import ResourceNotFoundError
from app.schemas.project import ProjectCreate
from app.services import ProjectService


def test_service_create_project(db_session):

    service = ProjectService(db_session)

    project = service.create_project(
        ProjectCreate(name="Service Test Project")
    )

    assert project.id is not None
    assert project.name == "Service Test Project"

    result = service.get_project(project.id)

    assert result.id == project.id


def test_service_missing_project(db_session):

    service = ProjectService(db_session)

    with pytest.raises(ResourceNotFoundError):

        service.get_project(uuid4())


def test_service_rollback_on_database_error(db_session):

    service = ProjectService(db_session)

    original_create = service.repository.create

    def failing_create(data):

        original_create(data)

        raise SQLAlchemyError(
            "Simulated database failure"
        )

    with patch.object(
        service.repository,
        "create",
        side_effect=failing_create
    ):

        with patch.object(
            db_session,
            "rollback",
            wraps=db_session.rollback
        ) as rollback_mock:

            with pytest.raises(SQLAlchemyError):

                service.create_project(
                    ProjectCreate(
                        name="Failed Project"
                    )
                )

            rollback_mock.assert_called_once()

    assert service.repository.count() == 0


def test_service_recovers_after_failure(db_session):

    service = ProjectService(db_session)

    with patch.object(
        service.repository,
        "create",
        side_effect=SQLAlchemyError(
            "Simulated database failure"
        )
    ):

        with pytest.raises(SQLAlchemyError):

            service.create_project(
                ProjectCreate(
                    name="Failed Project"
                )
            )

    project = service.create_project(
        ProjectCreate(
            name="Successful Project"
        )
    )

    assert project.name == "Successful Project"
    assert service.repository.count() == 1
