import uuid

import pytest

from unittest.mock import MagicMock

from app.llm.types import (
    LLMResponse,
    TokenUsage,
)


BASE_URL = "/api/v1/models"


@pytest.fixture
def model_payload():

    return {
        "name": "Test Model",
        "provider": "ollama",
        "model_identifier": "test-model",
        "input_cost_per_million": "0",
        "output_cost_per_million": "0",
    }


@pytest.fixture
def registered_model(client, model_payload):

    response = client.post(
        BASE_URL,
        json=model_payload,
    )

    assert response.status_code == 201

    return response.json()


def test_register_model(client, model_payload):

    response = client.post(
        BASE_URL,
        json=model_payload,
    )

    assert response.status_code == 201
    assert response.json()["provider"] == "ollama"


def test_list_models(client, registered_model):

    response = client.get(BASE_URL)

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_get_model(client, registered_model):

    model_id = registered_model["id"]

    response = client.get(
        f"{BASE_URL}/{model_id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == model_id


def test_model_not_found(client):

    response = client.get(
        f"{BASE_URL}/{uuid.uuid4()}"
    )

    assert response.status_code == 404


def test_duplicate_registration(
    client,
    registered_model,
    model_payload,
):

    response = client.post(
        BASE_URL,
        json=model_payload,
    )

    assert response.status_code == 409


def test_update_model(client, registered_model):

    model_id = registered_model["id"]

    response = client.patch(
        f"{BASE_URL}/{model_id}",
        json={
            "default_temperature": 0.5
        },
    )

    assert response.status_code == 200

    assert response.json()[
        "default_temperature"
    ] == 0.5


def test_deactivate_model(
    client,
    registered_model,
):

    model_id = registered_model["id"]

    response = client.post(
        f"{BASE_URL}/{model_id}/deactivate"
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_activate_model(
    client,
    registered_model,
):

    model_id = registered_model["id"]

    client.post(
        f"{BASE_URL}/{model_id}/deactivate"
    )

    response = client.post(
        f"{BASE_URL}/{model_id}/activate"
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is True


def test_inactive_model_inference(
    client,
    registered_model,
):

    model_id = registered_model["id"]

    client.post(
        f"{BASE_URL}/{model_id}/deactivate"
    )

    response = client.post(
        f"{BASE_URL}/{model_id}/test",
        json={"prompt": "Test"},
    )

    assert response.status_code == 409


def test_successful_inference(
    client,
    registered_model,
    monkeypatch,
):

    model_id = registered_model["id"]

    adapter = MagicMock()

    adapter.generate.return_value = LLMResponse(
        provider="ollama",
        model_identifier="test-model",
        text="Mocked API response",
        usage=TokenUsage(
            input_tokens=10,
            output_tokens=20,
            total_tokens=30,
        ),
        latency_ms=100,
    )

    monkeypatch.setattr(
        "app.services.llm_model_service.LLMAdapterFactory.create",
        lambda **kwargs: adapter,
    )

    response = client.post(
        f"{BASE_URL}/{model_id}/test",
        json={"prompt": "What is TCP?"},
    )

    assert response.status_code == 200

    assert response.json()["text"] == (
        "Mocked API response"
    )

    assert response.json()["usage"][
        "total_tokens"
    ] == 30


@pytest.mark.parametrize(
    "payload",
    [
        {"prompt": ""},
        {"prompt": "Test", "temperature": 5},
        {"prompt": "Test", "max_tokens": 0},
        {"prompt": "Test", "timeout_seconds": 121},
    ],
)
def test_invalid_inference_request(
    client,
    registered_model,
    payload,
):

    model_id = registered_model["id"]

    response = client.post(
        f"{BASE_URL}/{model_id}/test",
        json=payload,
    )

    assert response.status_code == 422


def test_filter_models(client, registered_model):

    response = client.get(
        BASE_URL,
        params={
            "provider": "ollama",
            "is_active": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_invalid_pagination(client):

    response = client.get(
        BASE_URL,
        params={"limit": 101},
    )

    assert response.status_code == 422