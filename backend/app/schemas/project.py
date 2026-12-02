
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectBase(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str = Field(
        ...,
        min_length=3,
        max_length=150,
        description="Name of the evaluation project"
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
        description="Description of the evaluation project"
    )


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str | None = Field(
        default=None,
        min_length=3,
        max_length=150
    )

    description: str | None = Field(
        default=None,
        max_length=2000
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Project name cannot be null")

        return value


class ProjectResponse(ProjectBase):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):

    items: list[ProjectResponse]

    total: int = Field(ge=0)

    limit: int = Field(ge=1)

    offset: int = Field(ge=0)
