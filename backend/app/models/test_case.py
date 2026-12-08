import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TestCase(Base):
    __tablename__ = "test_cases"

    __table_args__ = (
        UniqueConstraint(
            "dataset_version_id",
            "position",
            name="uq_test_case_position",
        ),
        # Target of the evaluation_jobs composite foreign key.
        UniqueConstraint(
            "id",
            "dataset_version_id",
            name="uq_test_case_id_dataset_version",
        ),
        CheckConstraint(
            "position >= 1",
            name="ck_test_case_position_positive",
        ),
        CheckConstraint(
            "char_length(trim(input)) > 0",
            name="ck_test_case_input_not_empty",
        ),
        CheckConstraint(
            "char_length(trim(expected_output)) > 0",
            name="ck_test_case_expected_output_not_empty",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dataset_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    input: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    expected_output: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    context: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    category: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata",
        JSONB(none_as_null=True),
        nullable=True,
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )