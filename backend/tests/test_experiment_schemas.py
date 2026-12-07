from uuid import uuid4

import pytest

from pydantic import ValidationError

from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentUpdate,
    ExperimentModelCreate,
)


@pytest.fixture
def payload():
    return {
        "name": "Networking Evaluation",
        "dataset_version_id": uuid4(),
        "models": [
            {"llm_model_id": uuid4()}
        ],
        "metrics": ["exact_match", "token_f1"],
    }


def test_valid_experiment(payload):
    experiment = ExperimentCreate(**payload)

    assert experiment.name == payload["name"]
    assert len(experiment.models) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", ""),
        ("name", "ab"),
        ("models", []),
        ("metrics", []),
        ("metrics", ["invalid_metric"]),
        ("metrics", ["exact_match", "exact_match"]),
        ("dataset_version_id", "invalid-uuid"),
        ("status", "completed"),
    ],
)
def test_invalid_experiment(payload, field, value):
    payload[field] = value

    with pytest.raises(ValidationError):
        ExperimentCreate(**payload)


def test_duplicate_models(payload):
    model_id = uuid4()

    payload["models"] = [
        {"llm_model_id": model_id},
        {"llm_model_id": model_id},
    ]

    with pytest.raises(ValidationError):
        ExperimentCreate(**payload)


@pytest.mark.parametrize(
    "field,value",
    [
        ("temperature", -1),
        ("temperature", 3),
        ("temperature", float("nan")),
        ("max_tokens", 0),
        ("timeout_seconds", 0),
        ("timeout_seconds", 601),
    ],
)
def test_invalid_model_configuration(field, value):

    with pytest.raises(ValidationError):
        ExperimentModelCreate(
            llm_model_id=uuid4(),
            **{field: value},
        )


def test_optional_model_configuration():

    model = ExperimentModelCreate(
        llm_model_id=uuid4()
    )

    assert model.temperature is None
    assert model.max_tokens is None
    assert model.timeout_seconds is None


def test_partial_update():

    update = ExperimentUpdate(name="Updated Experiment")

    assert update.model_dump(exclude_unset=True) == {
        "name": "Updated Experiment"
    }


def test_null_name_rejected():

    with pytest.raises(ValidationError):
        ExperimentUpdate(name=None)


def test_configuration_update_rejected():

    with pytest.raises(ValidationError):
        ExperimentUpdate(metrics=["exact_match"])