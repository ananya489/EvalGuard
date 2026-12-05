from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import httpx

from app.llm.gemini import GeminiAdapter
from app.llm.groq import GroqAdapter
from app.llm.ollama import OllamaAdapter

from app.llm.types import LLMRequest

from app.llm.exceptions import (
    LLMInvalidResponseError,
    LLMTimeoutError,
    LLMModelNotFoundError,
)


def test_gemini_normalization():

    adapter = GeminiAdapter(
        model_identifier="test-model",
        api_key="fake-key",
    )

    raw = SimpleNamespace(
        text="Test answer",
        candidates=[
            SimpleNamespace(
                finish_reason="STOP"
            )
        ],
        usage_metadata=SimpleNamespace(
            prompt_token_count=10,
            candidates_token_count=20,
            total_token_count=30,
        ),
        response_id="gemini-test-id",
    )

    response = adapter._normalize_response(
        raw,
        100.0,
    )

    assert response.provider == "gemini"
    assert response.text == "Test answer"
    assert response.usage.total_tokens == 30


def test_groq_normalization():

    adapter = GroqAdapter(
        model_identifier="test-model",
        api_key="fake-key",
    )

    raw = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="Test answer"
                ),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
        ),
        id="groq-test-id",
    )

    response = adapter._normalize_response(
        raw,
        100.0,
    )

    assert response.provider == "groq"
    assert response.text == "Test answer"
    assert response.usage.total_tokens == 30


def test_ollama_normalization():

    adapter = OllamaAdapter("test-model")

    raw = {
        "done": True,
        "message": {
            "content": "Test answer"
        },
        "prompt_eval_count": 10,
        "eval_count": 20,
        "done_reason": "stop",
    }

    response = adapter._normalize_response(
        raw,
        100.0,
    )

    assert response.provider == "ollama"
    assert response.usage.total_tokens == 30


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"done": False},
        {"done": True},
        {
            "done": True,
            "message": {"content": ""},
        },
        {
            "done": True,
            "message": {"content": "Answer"},
            "eval_count": -1,
        },
    ],
)
def test_ollama_invalid_response(raw):

    adapter = OllamaAdapter("test-model")

    with pytest.raises(LLMInvalidResponseError):

        adapter._normalize_response(
            raw,
            100.0,
        )


def test_ollama_timeout(monkeypatch):

    client = MagicMock()

    client.__enter__.return_value = client

    client.post.side_effect = httpx.ReadTimeout(
        "Test timeout"
    )

    monkeypatch.setattr(
        "app.llm.ollama.httpx.Client",
        lambda **kwargs: client,
    )

    adapter = OllamaAdapter("test-model")

    with pytest.raises(LLMTimeoutError):

        adapter.generate(
            LLMRequest(prompt="Test")
        )


def test_ollama_model_not_found(monkeypatch):

    client = MagicMock()

    client.__enter__.return_value = client

    client.post.return_value = httpx.Response(
        status_code=404,
        request=httpx.Request(
            "POST",
            "http://127.0.0.1:11434/api/chat",
        ),
    )

    monkeypatch.setattr(
        "app.llm.ollama.httpx.Client",
        lambda **kwargs: client,
    )

    adapter = OllamaAdapter("test-model")

    with pytest.raises(LLMModelNotFoundError):

        adapter.generate(
            LLMRequest(prompt="Test")
        )