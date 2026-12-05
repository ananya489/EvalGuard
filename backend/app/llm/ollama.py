from time import perf_counter

import httpx

from app.llm.base import BaseLLMAdapter

from app.llm.types import (
    LLMRequest,
    LLMResponse,
    TokenUsage,
)

from app.llm.exceptions import (
    LLMConfigurationError,
    LLMAuthenticationError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMConnectionError,
    LLMProviderError,
    LLMServiceUnavailableError,
    LLMInvalidResponseError,
    LLMModelNotFoundError,
)

from app.schemas.llm_model import LLMProvider


class OllamaAdapter(BaseLLMAdapter):

    def __init__(
        self,
        model_identifier: str,
        base_url: str = "http://127.0.0.1:11434",
    ) -> None:

        super().__init__(
            model_identifier=model_identifier
        )

        if not base_url or not base_url.strip():
            raise LLMConfigurationError(
                "Ollama base URL is not configured"
            )

        self._base_url = base_url.strip().rstrip("/")

        try:
            url = httpx.URL(self._base_url)

            if url.scheme not in ("http", "https") or not url.host:
                raise ValueError("Invalid URL")

        except (httpx.InvalidURL, ValueError) as exc:

            raise LLMConfigurationError(
                "Invalid Ollama base URL"
            ) from exc

    @property
    def provider(self) -> LLMProvider:
        return "ollama"

    def generate(
        self,
        request: LLMRequest,
    ) -> LLMResponse:

        messages = []

        if request.system_prompt:

            messages.append({
                "role": "system",
                "content": request.system_prompt,
            })

        messages.append({
            "role": "user",
            "content": request.prompt,
        })

        payload = {
            "model": self.model_identifier,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }

        start_time = perf_counter()

        try:

            with httpx.Client(
                timeout=float(request.timeout_seconds),
                transport=httpx.HTTPTransport(retries=0),
                trust_env=False,
            ) as client:

                response = client.post(
                    f"{self._base_url}/api/chat",
                    json=payload,
                )

                response.raise_for_status()

        except httpx.TimeoutException as exc:

            raise LLMTimeoutError(
                "Ollama request timed out"
            ) from exc

        except httpx.HTTPStatusError as exc:

            raise self._map_api_error(exc) from exc

        except httpx.RequestError as exc:

            raise LLMConnectionError(
                "Unable to communicate with Ollama"
            ) from exc

        latency_ms = (
            perf_counter() - start_time
        ) * 1000

        try:

            data = response.json()

        except ValueError as exc:

            raise LLMInvalidResponseError(
                "Ollama returned invalid JSON"
            ) from exc

        return self._normalize_response(
            data=data,
            latency_ms=latency_ms,
        )

    def _normalize_response(
        self,
        data: dict,
        latency_ms: float,
    ) -> LLMResponse:

        if not isinstance(data, dict):

            raise LLMInvalidResponseError(
                "Invalid Ollama response structure"
            )

        if data.get("error"):

            raise LLMProviderError(
                "Ollama returned an inference error"
            )

        if data.get("done") is not True:

            raise LLMInvalidResponseError(
                "Ollama returned an incomplete response"
            )

        message = data.get("message")

        if not isinstance(message, dict):

            raise LLMInvalidResponseError(
                "Ollama returned no response message"
            )

        text = message.get("content")

        if not isinstance(text, str) or not text.strip():

            raise LLMInvalidResponseError(
                "Ollama returned no generated text"
            )

        input_tokens = data.get("prompt_eval_count")

        output_tokens = data.get("eval_count")

        for count in (input_tokens, output_tokens):

            if count is not None and (
                type(count) is not int or count < 0
            ):

                raise LLMInvalidResponseError(
                    "Ollama returned invalid token usage"
                )

        total_tokens = None

        if (
            input_tokens is not None
            and output_tokens is not None
        ):

            total_tokens = input_tokens + output_tokens

        usage = TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

        return LLMResponse(
            provider=self.provider,
            model_identifier=self.model_identifier,
            text=text,
            usage=usage,
            latency_ms=round(latency_ms, 3),
            cost_usd=None,
            finish_reason=data.get("done_reason"),
            provider_request_id=None,
        )

    @staticmethod
    def _map_api_error(
        exc: httpx.HTTPStatusError,
    ) -> Exception:

        status_code = exc.response.status_code

        if status_code in (401, 403):

            return LLMAuthenticationError(
                "Ollama authentication or access failed"
            )

        if status_code == 404:

            return LLMModelNotFoundError(
                "Ollama model or endpoint was not found"
            )

        if status_code == 429:

            return LLMRateLimitError(
                "Ollama request limit exceeded"
            )

        if status_code in (408, 504):

            return LLMTimeoutError(
                "Ollama request timed out"
            )

        if status_code in (500, 502, 503):

            return LLMServiceUnavailableError(
                "Ollama service is temporarily unavailable"
            )

        if status_code in (400, 422):

            return LLMConfigurationError(
                "Ollama rejected the request configuration"
            )

        return LLMProviderError(
            f"Ollama API request failed: HTTP {status_code}"
        )