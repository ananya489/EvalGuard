
import pytest

from pydantic import ValidationError

from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
)


def test_valid_project_create():

    project = ProjectCreate(
        name="EvalGuard Testing",
        description="Testing project schema"
    )

    assert project.name == "EvalGuard Testing"
    assert project.description == "Testing project schema"


def test_project_name_whitespace():

    project = ProjectCreate(
        name="   EvalGuard Testing   "
    )

    assert project.name == "EvalGuard Testing"


@pytest.mark.parametrize(
    "name",
    ["", "AB", "   ", "A" * 151]
)
def test_invalid_project_name(name):

    with pytest.raises(ValidationError):
        ProjectCreate(name=name)


def test_missing_project_name():

    with pytest.raises(ValidationError):
        ProjectCreate()


def test_invalid_description_length():

    with pytest.raises(ValidationError):
        ProjectCreate(
            name="Test Project",
            description="A" * 2001
        )


def test_unexpected_project_field():

    with pytest.raises(ValidationError):
        ProjectCreate(
            name="Test Project",
            price=500
        )


def test_partial_project_update():

    update = ProjectUpdate(
        name="Updated Project"
    )

    assert update.model_dump(
        exclude_unset=True
    ) == {
        "name": "Updated Project"
    }


def test_null_project_name():

    with pytest.raises(ValidationError):
        ProjectUpdate(name=None)


def test_null_project_description():

    update = ProjectUpdate(description=None)

    assert update.model_dump(
        exclude_unset=True
    ) == {
        "description": None
    }
