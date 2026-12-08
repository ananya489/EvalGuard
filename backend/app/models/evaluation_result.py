import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EvaluationResult(Base):
    """Normalized model output for one evaluation job.

    At most one row per job: a repeated write for the same job (for
    example after an at-least-once retry) updates this row instead of
    inserting a duplicate. The composite foreign key keeps the
    denormalized experiment, model snapshot and test case ids consistent
    with the job.
    """

    __tablename__ = "evaluation_results"

    __table_args__ = (
        ForeignKeyConstraint(
            [
                "job_id",
                "experiment_id",
                "experiment_model_id",
                "test_case_id",
            ],
            [
                "evaluation_jobs.id",
                "evaluation_jobs.experiment_id",
                "evaluation_jobs.experiment_model_id",
                "evaluation_jobs.test_case_id",
            ],
            name="fk_evaluation_result_job",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "job_id",
            name="uq_evaluation_result_job",
        ),
        CheckConstraint(
            "input_tokens IS NULL OR input_tokens >= 0",
            name="ck_evaluation_result_input_tokens",
        ),
        CheckConstraint(
            "output_tokens IS NULL OR output_tokens >= 0",
            name="ck_evaluation_result_output_tokens",
        ),
        CheckConstraint(
            "total_tokens IS NULL OR total_tokens >= 0",
            name="ck_evaluation_result_total_tokens",
        ),
        CheckConstraint(
            "latency_ms >= 0",
            name="ck_evaluation_result_latency",
        ),
        CheckConstraint(
            "cost_usd IS NULL OR cost_usd >= 0",
            name="ck_evaluation_result_cost",
        ),
        CheckConstraint(
            "attempt_number >= 1",
            name="ck_evaluation_result_attempt",
        ),
        Index(
            "ix_evaluation_results_experiment_model",
            "experiment_id",
            "experiment_model_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    experiment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    experiment_model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    response_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    finish_reason: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    input_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    output_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    total_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    latency_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    cost_usd: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 10),
        nullable=True,
    )

    provider_request_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
