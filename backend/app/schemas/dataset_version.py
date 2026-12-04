import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DatasetVersionCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    notes: str | None = Field(
        default=None,
        max_length=2000,
    )


class DatasetVersionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: uuid.UUID
    dataset_id: uuid.UUID

    version_number: int = Field(ge=1)

    source_format: Literal["csv", "json"]

    checksum: str = Field(
        pattern=r"^[a-f0-9]{64}$",
    )

    test_case_count: int = Field(gt=0)

    notes: str | None = None

    created_at: datetime


class DatasetVersionListResponse(BaseModel):
    items: list[DatasetVersionResponse]

    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)