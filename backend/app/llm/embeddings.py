"""Text embedding adapters used by the semantic similarity metric."""

from abc import ABC, abstractmethod

import httpx

from app.core.config import settings
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMConnectionError,
    LLMInvalidResponseError,
    LLMTimeoutError,
)


class BaseEmbeddingAdapter(ABC):

    def __init__(self, model_identifier: str) -> None:

        if not model_identifier or not model_identifier.strip():
            raise LLMConfigurationError("Embedding model is not configured")

        self.model_identifier = model_identifier.strip()

    @abstractmethod
    def embed(
        self,
        texts: list[str],
        timeout_seconds: int,
    ) -> list[list[float]]:
        """Return one embedding vector per input text, in order."""


def _validate_vectors(vectors, expected: int) -> list[list[float]]:

    if not isinstance(vectors, list) or len(vectors) != expected:
        raise LLMInvalidResponseError(
            "Embedding response has the wrong number of vectors"
        )

    result = []

    for vector in vectors:

        if (
            not isinstance(vector, list)
            or not vector
            or not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                for value in vector
            )
        ):
            raise LLMInvalidResponseError("Embedding vector is invalid")

        result.append([float(value) for value in vector])

    return result


class OllamaEmbeddingAdapter(BaseEmbeddingAdapter):

    def __init__(
        self,
        model_identifier: str,
        base_url: str,
    ) -> None:

        super().__init__(model_identifier)

        if not base_url or not base_url.strip():
            raise LLMConfigurationError("Ollama base URL is not configured")

        self._base_url = base_url.strip().rstrip("/")

    def embed(
        self,
        texts: list[str],
        timeout_seconds: int,
    ) -> list[list[float]]:

        # Imported lazily to reuse the chat adapter's HTTP error mapping.
        from app.llm.ollama import OllamaAdapter

        try:

            with httpx.Client(
                timeout=float(timeout_seconds),
                transport=httpx.HTTPTransport(retries=0),
                trust_env=False,
            ) as client:

                response = client.post(
                    f"{self._base_url}/api/embed",
                    json={"model": self.model_identifier, "input": texts},
                )

                response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("Ollama embedding request timed out") from exc

        except httpx.HTTPStatusError as exc:
            raise OllamaAdapter._map_api_error(exc) from exc

        except httpx.RequestError as exc:
            raise LLMConnectionError(
                "Unable to communicate with Ollama"
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMInvalidResponseError(
                "Ollama returned invalid JSON"
            ) from exc

        if not isinstance(data, dict):
            raise LLMInvalidResponseError("Invalid Ollama embedding response")

        return _validate_vectors(data.get("embeddings"), len(texts))


class GeminiEmbeddingAdapter(BaseEmbeddingAdapter):

    def __init__(self, model_identifier: str, api_key: str) -> None:

        super().__init__(model_identifier)

        if not api_key or not api_key.strip():
            raise LLMConfigurationError("Gemini API key is not configured")

        self._api_key = api_key

    def embed(
        self,
        texts: list[str],
        timeout_seconds: int,
    ) -> list[list[float]]:

        from google import genai
        from google.genai import errors, types
        import httpx2

        from app.llm.gemini import GeminiAdapter

        try:

            with genai.Client(
                api_key=self._api_key,
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=timeout_seconds * 1000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            ) as client:

                response = client.models.embed_content(
                    model=self.model_identifier,
                    contents=texts,
                )

        except errors.APIError as exc:
            raise GeminiAdapter._map_api_error(exc) from exc

        except (httpx2.TimeoutException, TimeoutError) as exc:
            raise LLMTimeoutError("Gemini embedding request timed out") from exc

        except httpx2.TransportError as exc:
            raise LLMConnectionError(
                "Unable to communicate with Gemini"
            ) from exc

        embeddings = getattr(response, "embeddings", None) or []

        return _validate_vectors(
            [getattr(item, "values", None) for item in embeddings],
            len(texts),
        )


def create_embedding_adapter(
    provider: str | None = None,
    model_identifier: str | None = None,
) -> BaseEmbeddingAdapter:
    """Build the configured embedding adapter (EMBEDDING_PROVIDER/MODEL)."""

    provider = provider or settings.EMBEDDING_PROVIDER
    model_identifier = model_identifier or settings.EMBEDDING_MODEL

    if provider == "ollama":
        return OllamaEmbeddingAdapter(
            model_identifier=model_identifier,
            base_url=settings.OLLAMA_BASE_URL,
        )

    if provider == "gemini":

        api_key = settings.GEMINI_API_KEY

        if api_key is None:
            raise LLMConfigurationError("Gemini API key is not configured")

        return GeminiEmbeddingAdapter(
            model_identifier=model_identifier,
            api_key=api_key.get_secret_value(),
        )

    raise LLMConfigurationError(f"Unsupported embedding provider: {provider}")
