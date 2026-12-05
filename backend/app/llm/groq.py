from time import perf_counter

from groq import (
    Groq,
    APIConnectionError,
    APITimeoutError,
    APIStatusError,
)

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


class GroqAdapter(BaseLLMAdapter):

    def __init__(
        self,
        model_identifier: str,
        api_key: str,
    ) -> None:

        super().__init__(
            model_identifier=model_identifier
        )

        if not api_key or not api_key.strip():
            raise LLMConfigurationError(
                "Groq API key is not configured"
            )

        self._api_key = api_key.strip()

    @property
    def provider(self) -> LLMProvider:
        return "groq"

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

        start_time = perf_counter()

        try:

            with Groq(
                api_key=self._api_key,
                timeout=float(request.timeout_seconds),
                max_retries=0,
            ) as client:

                response = client.chat.completions.create(
                    model=self.model_identifier,
                    messages=messages,
                    temperature=request.temperature,
                    max_completion_tokens=request.max_tokens,
                    stream=False,
                )

        except APITimeoutError as exc:

            raise LLMTimeoutError(
                "Groq request timed out"
            ) from exc

        except APIConnectionError as exc:

            raise LLMConnectionError(
                "Unable to communicate with Groq"
            ) from exc

        except APIStatusError as exc:

            raise self._map_api_error(exc) from exc

        latency_ms = (
            perf_counter() - start_time
        ) * 1000

        return self._normalize_response(
            response=response,
            latency_ms=latency_ms,
        )

    def _normalize_response(
        self,
        response,
        latency_ms: float,
    ) -> LLMResponse:

        if not response.choices:
            raise LLMInvalidResponseError(
                "Groq returned no response choices"
            )

        choice = response.choices[0]

        text = choice.message.content

        if text is None or not text.strip():
            raise LLMInvalidResponseError(
                "Groq returned no generated text"
            )

        usage = TokenUsage()

        if response.usage is not None:

            usage = TokenUsage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens,
            )

        return LLMResponse(
            provider=self.provider,
            model_identifier=self.model_identifier,
            text=text,
            usage=usage,
            latency_ms=round(latency_ms, 3),
            cost_usd=None,
            finish_reason=choice.finish_reason,
            provider_request_id=response.id,
        )

    @staticmethod
    def _map_api_error(
        exc: APIStatusError,
    ) -> Exception:

        status_code = exc.status_code

        if status_code in (401, 403):
            return LLMAuthenticationError(
                "Groq authentication or access failed"
            )

        if status_code == 404:
            return LLMModelNotFoundError(
                "Requested Groq model was not found"
            )

        if status_code == 429:
            return LLMRateLimitError(
                "Groq rate limit or quota exceeded"
            )

        if status_code in (408, 504):
            return LLMTimeoutError(
                "Groq request timed out"
            )

        if status_code in (500, 502, 503):
            return LLMServiceUnavailableError(
                "Groq service is temporarily unavailable"
            )

        if status_code in (400, 422):
            return LLMConfigurationError(
                "Groq rejected the request configuration"
            )

        return LLMProviderError(
            f"Groq API request failed: HTTP {status_code}"
        )