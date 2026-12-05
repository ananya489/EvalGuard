from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.llm_model import LLMProvider


class LLMRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    prompt: str = Field(min_length=1)

    system_prompt: str | None = None

    temperature: float = Field(
        default=0.2,
        ge=0,
        le=2,
    )

    max_tokens: int = Field(
        default=1024,
        ge=1,
        le=2147483647,
    )

    timeout_seconds: int = Field(
        default=60,
        ge=1,
        le=600,
    )


class TokenUsage(BaseModel):

    input_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    output_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    total_tokens: int | None = Field(
        default=None,
        ge=0,
    )


class LLMResponse(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    provider: LLMProvider

    model_identifier: str

    text: str

    usage: TokenUsage = Field(
        default_factory=TokenUsage,
    )

    latency_ms: float = Field(ge=0)

    cost_usd: Decimal | None = Field(
        default=None,
        ge=0,
    )

    finish_reason: str | None = None

    provider_request_id: str | None = None