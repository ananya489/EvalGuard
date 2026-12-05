import pytest

from pydantic import ValidationError

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
    LLMModelTestRequest,
)


def valid_model_data():

    return {
        "name": "Local Qwen 7B",
        "provider": "ollama",
        "model_identifier": "qwen2.5:7b",
    }


def test_valid_model_creation():

    model = LLMModelCreate(
        **valid_model_data()
    )

    assert model.provider == "ollama"
    assert model.is_active is True
    assert model.default_temperature == 0.2
    assert model.default_max_tokens == 1024


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", ""),
        ("provider", "invalid"),
        ("model_identifier", ""),
        ("default_temperature", -1),
        ("default_temperature", 3),
        ("default_max_tokens", 0),
        ("timeout_seconds", 0),
        ("timeout_seconds", 601),
        ("input_cost_per_million", -1),
        ("output_cost_per_million", -1),
    ],
)
def test_invalid_model_creation(field, value):

    data = valid_model_data()
    data[field] = value

    with pytest.raises(ValidationError):

        LLMModelCreate(**data)


def test_partial_update():

    update = LLMModelUpdate(
        default_temperature=0.5
    )

    assert update.model_dump(
        exclude_unset=True
    ) == {
        "default_temperature": 0.5
    }


def test_provider_cannot_be_updated():

    with pytest.raises(ValidationError):

        LLMModelUpdate(
            provider="groq"
        )


def test_explicit_null_rejected():

    with pytest.raises(ValidationError):

        LLMModelUpdate(name=None)


def test_valid_inference_request():

    request = LLMModelTestRequest(
        prompt="What is TCP?"
    )

    assert request.prompt == "What is TCP?"
    assert request.temperature is None


@pytest.mark.parametrize(
    "data",
    [
        {"prompt": ""},
        {"prompt": "   "},
        {"prompt": "Test", "temperature": 3},
        {"prompt": "Test", "max_tokens": 0},
        {"prompt": "Test", "max_tokens": 8193},
        {"prompt": "Test", "timeout_seconds": 121},
    ],
)
def test_invalid_inference_request(data):

    with pytest.raises(ValidationError):

        LLMModelTestRequest(**data)