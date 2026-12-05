import uuid

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from app.services.llm_model_service import (
    LLMModelService,
)

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
)

from app.core.exceptions import (
    ConflictError,
    ResourceNotFoundError,
)

from app.llm.types import (
    LLMResponse,
    TokenUsage,
)


@pytest.fixture
def service(db_session):

    return LLMModelService(db_session)


@pytest.fixture
def model_data():

    return LLMModelCreate(
        name="Test Model",
        provider="ollama",
        model_identifier="test-model",
        input_cost_per_million=Decimal("0"),
        output_cost_per_million=Decimal("0"),
    )


def test_create_model(service, model_data):

    model = service.create_model(model_data)

    assert model.id is not None


def test_duplicate_model(service, model_data):

    service.create_model(model_data)

    with pytest.raises(ConflictError):

        service.create_model(model_data)


def test_model_not_found(service):

    with pytest.raises(ResourceNotFoundError):

        service.get_model(uuid.uuid4())


def test_update_model(service, model_data):

    model = service.create_model(model_data)

    updated = service.update_model(
        model.id,
        LLMModelUpdate(
            default_temperature=0.8
        ),
    )

    assert updated.default_temperature == 0.8


def test_deactivate_model(service, model_data):

    model = service.create_model(model_data)

    updated = service.deactivate_model(model.id)

    assert updated.is_active is False


def test_activate_model(service, model_data):

    model = service.create_model(model_data)

    service.deactivate_model(model.id)

    updated = service.activate_model(model.id)

    assert updated.is_active is True


def test_inactive_model_inference(
    service,
    model_data,
):

    model = service.create_model(model_data)

    service.deactivate_model(model.id)

    with pytest.raises(ConflictError):

        service.generate(
            model.id,
            prompt="Test prompt",
        )


def test_database_driven_inference(
    service,
    model_data,
    monkeypatch,
):

    model = service.create_model(model_data)

    adapter = MagicMock()

    adapter.generate.return_value = LLMResponse(
        provider="ollama",
        model_identifier="test-model",
        text="Mocked response",
        usage=TokenUsage(
            input_tokens=10,
            output_tokens=20,
            total_tokens=30,
        ),
        latency_ms=100,
    )

    factory = MagicMock(return_value=adapter)

    monkeypatch.setattr(
        "app.services.llm_model_service.LLMAdapterFactory.create",
        factory,
    )

    response = service.generate(
        model.id,
        prompt="Test prompt",
        temperature=0.7,
    )

    assert response.text == "Mocked response"
    assert response.usage.total_tokens == 30
    assert response.cost_usd == Decimal("0")

    request = adapter.generate.call_args.args[0]

    assert request.temperature == 0.7
    assert request.prompt == "Test prompt"

    factory.assert_called_once_with(
        provider="ollama",
        model_identifier="test-model",
    )