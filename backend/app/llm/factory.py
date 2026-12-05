from app.core.config import settings

from app.llm.base import BaseLLMAdapter
from app.llm.gemini import GeminiAdapter
from app.llm.groq import GroqAdapter
from app.llm.ollama import OllamaAdapter

from app.llm.exceptions import LLMConfigurationError
from app.schemas.llm_model import LLMProvider


class LLMAdapterFactory:

    @staticmethod
    def create(
        provider: LLMProvider,
        model_identifier: str,
    ) -> BaseLLMAdapter:

        if not model_identifier or not model_identifier.strip():

            raise LLMConfigurationError(
                "Model identifier cannot be empty"
            )

        model_identifier = model_identifier.strip()

        if provider == "gemini":

            api_key = settings.GEMINI_API_KEY

            if api_key is None or not api_key.get_secret_value().strip():

                raise LLMConfigurationError(
                    "Gemini API key is not configured"
                )

            return GeminiAdapter(
                model_identifier=model_identifier,
                api_key=api_key.get_secret_value(),
            )

        if provider == "groq":

            api_key = settings.GROQ_API_KEY

            if api_key is None or not api_key.get_secret_value().strip():

                raise LLMConfigurationError(
                    "Groq API key is not configured"
                )

            return GroqAdapter(
                model_identifier=model_identifier,
                api_key=api_key.get_secret_value(),
            )

        if provider == "ollama":

            return OllamaAdapter(
                model_identifier=model_identifier,
                base_url=settings.OLLAMA_BASE_URL,
            )

        raise LLMConfigurationError(
            f"Unsupported LLM provider: {provider}"
        )