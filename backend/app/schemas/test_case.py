import uuid
from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AliasChoices,
)


class TestCaseBase(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    input: str = Field(
        min_length=1,
        max_length=20000,
    )

    expected_output: str = Field(
        min_length=1,
        max_length=20000,
    )

    context: str | None = Field(
        default=None,
        max_length=50000,
    )

    category: str | None = Field(
        default=None,
        max_length=100,
    )

    metadata: dict[str, Any] | None = None


class TestCaseCreate(TestCaseBase):
    pass


class TestCaseResponse(TestCaseBase):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: uuid.UUID
    dataset_version_id: uuid.UUID

    metadata: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "metadata_",
            "metadata",
        ),
    )

    position: int = Field(ge=1)

    created_at: datetime


class TestCaseListResponse(BaseModel):
    items: list[TestCaseResponse]

    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)