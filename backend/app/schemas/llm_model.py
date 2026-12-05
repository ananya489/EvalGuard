import uuid

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


LLMProvider = Literal["gemini", "groq", "ollama"]


class LLMModelBase(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    name: str = Field(
        min_length=3,
        max_length=150,
    )

    provider: LLMProvider

    model_identifier: str = Field(
        min_length=1,
        max_length=255,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    default_temperature: float = Field(
        default=0.2,
        ge=0,
        le=2,
    )

    default_max_tokens: int = Field(
        default=1024,
        ge=1,
        le=2147483647,
    )

    timeout_seconds: int = Field(
        default=60,
        ge=1,
        le=600,
    )

    input_cost_per_million: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=6,
    )

    output_cost_per_million: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=6,
    )

    is_active: bool = True


class LLMModelCreate(LLMModelBase):
    pass


class LLMModelUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    name: str | None = Field(
        default=None,
        min_length=3,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    default_temperature: float | None = Field(
        default=None,
        ge=0,
        le=2,
    )

    default_max_tokens: int | None = Field(
        default=None,
        ge=1,
        le=2147483647,
    )

    timeout_seconds: int | None = Field(
        default=None,
        ge=1,
        le=600,
    )

    input_cost_per_million: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=6,
    )

    output_cost_per_million: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=6,
    )

    is_active: bool | None = None

    @field_validator(
        "name",
        "default_temperature",
        "default_max_tokens",
        "timeout_seconds",
        "is_active",
    )
    @classmethod
    def reject_null_values(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")

        return value


class LLMModelResponse(LLMModelBase):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: uuid.UUID

    created_at: datetime

    updated_at: datetime


class LLMModelListResponse(BaseModel):

    items: list[LLMModelResponse]

    total: int = Field(ge=0)

    limit: int = Field(ge=1, le=100)

    offset: int = Field(ge=0)

class LLMModelTestRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )

    prompt: str = Field(
        min_length=1,
        max_length=20000,
    )

    system_prompt: str | None = Field(
        default=None,
        max_length=10000,
    )

    temperature: float | None = Field(
        default=None,
        ge=0,
        le=2,
    )

    max_tokens: int | None = Field(
        default=None,
        ge=1,
        le=8192,
    )

    timeout_seconds: int | None = Field(
        default=None,
        ge=1,
        le=120,
    )