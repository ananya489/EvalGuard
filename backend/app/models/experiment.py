import uuid
from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Integer,
    BigInteger,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)

from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.constants.experiment import ExperimentStatus


class Experiment(Base):

    __tablename__ = "experiments"

    __table_args__ = (
        # Target of the evaluation_jobs composite foreign key.
        UniqueConstraint(
            "id",
            "dataset_version_id",
            name="uq_experiment_id_dataset_version",
        ),
        CheckConstraint(
            "status IN ('draft', 'queued', 'running', "
            "'completed', 'failed', 'cancelled')",
            name="ck_experiment_status",
        ),
        CheckConstraint(
            "test_case_count > 0",
            name="ck_experiment_test_case_count",
        ),
        CheckConstraint(
            "total_tasks > 0",
            name="ck_experiment_total_tasks",
        ),
        CheckConstraint(
            "jsonb_typeof(metrics) = 'array'",
            name="ck_experiment_metrics_type",
        ),
        # Judge snapshot is all-or-nothing.
        CheckConstraint(
            "(judge_llm_model_id IS NULL AND judge_provider IS NULL "
            "AND judge_model_identifier IS NULL "
            "AND judge_timeout_seconds IS NULL) "
            "OR (judge_llm_model_id IS NOT NULL "
            "AND judge_provider IN ('gemini', 'groq', 'ollama') "
            "AND judge_model_identifier IS NOT NULL "
            "AND judge_timeout_seconds BETWEEN 1 AND 600)",
            name="ck_experiment_judge_snapshot",
        ),
        Index(
            "ix_experiments_project_status",
            "project_id",
            "status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default=ExperimentStatus.DRAFT.value,
        server_default=text("'draft'"),
        nullable=False,
    )

    metrics: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
    )

    system_prompt: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    test_case_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    total_tasks: Mapped[int] = mapped_column(
        BigInteger,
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

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Lineage: the experiment this one was rerun from (Module 11).
    parent_experiment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Snapshot of the LLM judge used by the llm_judge metric.
    judge_llm_model_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("llm_models.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    judge_provider: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    judge_model_identifier: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    judge_timeout_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
