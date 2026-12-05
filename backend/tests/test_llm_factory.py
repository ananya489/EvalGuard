import pytest

from pydantic import SecretStr

from app.llm.factory import LLMAdapterFactory

from app.llm.gemini import GeminiAdapter
from app.llm.groq import GroqAdapter
from app.llm.ollama import OllamaAdapter

from app.llm.exceptions import LLMConfigurationError

from app.core.config import settings


def test_create_gemini_adapter(monkeypatch):

    monkeypatch.setattr(
        settings,
        "GEMINI_API_KEY",
        SecretStr("fake-test-key"),
    )

    adapter = LLMAdapterFactory.create(
        "gemini",
        "test-model",
    )

    assert isinstance(adapter, GeminiAdapter)
    assert adapter.provider == "gemini"


def test_create_groq_adapter(monkeypatch):

    monkeypatch.setattr(
        settings,
        "GROQ_API_KEY",
        SecretStr("fake-test-key"),
    )

    adapter = LLMAdapterFactory.create(
        "groq",
        "test-model",
    )

    assert isinstance(adapter, GroqAdapter)
    assert adapter.provider == "groq"


def test_create_ollama_adapter(monkeypatch):

    monkeypatch.setattr(
        settings,
        "OLLAMA_BASE_URL",
        "http://127.0.0.1:11434",
    )

    adapter = LLMAdapterFactory.create(
        "ollama",
        "qwen2.5:7b",
    )

    assert isinstance(adapter, OllamaAdapter)
    assert adapter.provider == "ollama"


@pytest.mark.parametrize(
    "provider,setting_name",
    [
        ("gemini", "GEMINI_API_KEY"),
        ("groq", "GROQ_API_KEY"),
    ],
)
def test_missing_api_key(
    monkeypatch,
    provider,
    setting_name,
):

    monkeypatch.setattr(
        settings,
        setting_name,
        None,
    )

    with pytest.raises(LLMConfigurationError):

        LLMAdapterFactory.create(
            provider,
            "test-model",
        )


def test_unsupported_provider():

    with pytest.raises(LLMConfigurationError):

        LLMAdapterFactory.create(
            "invalid",
            "test-model",
        )


def test_empty_model_identifier():

    with pytest.raises(LLMConfigurationError):

        LLMAdapterFactory.create(
            "ollama",
            "   ",
        )