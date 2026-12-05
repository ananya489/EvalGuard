from time import perf_counter

from google import genai
from google.genai import errors, types
import httpx2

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


class GeminiAdapter(BaseLLMAdapter):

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
                "Gemini API key is not configured"
            )

        self._api_key = api_key.strip()

    @property
    def provider(self) -> LLMProvider:
        return "gemini"

    def generate(
        self,
        request: LLMRequest,
    ) -> LLMResponse:

        config = types.GenerateContentConfig(
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
            system_instruction=request.system_prompt,
            candidate_count=1,
        )

        start_time = perf_counter()

        try:
            with genai.Client(
                api_key=self._api_key,
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=request.timeout_seconds * 1000,
                    retry_options=types.HttpRetryOptions(
                        attempts=1
                    ),
                ),
            ) as client:

                response = client.models.generate_content(
                    model=self.model_identifier,
                    contents=request.prompt,
                    config=config,
                )

        except errors.APIError as exc:

            raise self._map_api_error(exc) from exc

        except (httpx2.TimeoutException, TimeoutError) as exc:

            raise LLMTimeoutError(
                "Gemini request timed out"
            ) from exc

        except httpx2.TransportError as exc:

            raise LLMConnectionError(
                "Unable to communicate with Gemini"
            ) from exc

        latency_ms = (
            perf_counter() - start_time
        ) * 1000

        return self._normalize_response(
            response=response,
            latency_ms=latency_ms,
        )

    def _normalize_response(
        self,
        response: types.GenerateContentResponse,
        latency_ms: float,
    ) -> LLMResponse:

        candidates = response.candidates or []

        if not candidates:
            raise LLMInvalidResponseError(
                "Gemini returned no response candidates"
            )

        text = response.text

        if text is None or not text.strip():
            raise LLMInvalidResponseError(
                "Gemini returned no generated text"
            )

        usage_metadata = response.usage_metadata

        usage = TokenUsage()

        if usage_metadata is not None:

            usage = TokenUsage(
                input_tokens=(
                    usage_metadata.prompt_token_count
                ),
                output_tokens=(
                    usage_metadata.candidates_token_count
                ),
                total_tokens=(
                    usage_metadata.total_token_count
                ),
            )

        finish_reason = candidates[0].finish_reason

        if finish_reason is not None:
            finish_reason = getattr(
                finish_reason,
                "value",
                str(finish_reason),
            )

        return LLMResponse(
            provider=self.provider,
            model_identifier=self.model_identifier,
            text=text,
            usage=usage,
            latency_ms=round(latency_ms, 3),
            cost_usd=None,
            finish_reason=finish_reason,
            provider_request_id=getattr(
                response,
                "response_id",
                None,
            ),
        )

    @staticmethod
    def _map_api_error(
        exc: errors.APIError,
    ) -> Exception:

        status_code = exc.code

        if status_code in (401, 403):
            return LLMAuthenticationError(
                "Gemini authentication or access failed"
            )

        if status_code == 404:
            return LLMModelNotFoundError(
                "Requested Gemini model was not found"
            )

        if status_code == 429:
            return LLMRateLimitError(
                "Gemini rate limit or quota exceeded"
            )

        if status_code in (408, 504):
            return LLMTimeoutError(
                "Gemini request timed out"
            )

        if status_code in (500, 502, 503):
            return LLMServiceUnavailableError(
                "Gemini service is temporarily unavailable"
            )

        if status_code == 400:
            return LLMConfigurationError(
                "Gemini rejected the request configuration"
            )

        return LLMProviderError(
            f"Gemini API request failed: HTTP {status_code}"
        )