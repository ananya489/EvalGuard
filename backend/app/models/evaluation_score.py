import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EvaluationScore(Base):
    """One metric's score for one job.

    Either ``score`` is set (0..1) or ``error_code`` records why the
    metric could not be computed; never both. Writes are idempotent per
    (job_id, metric).
    """

    __tablename__ = "evaluation_scores"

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
            name="fk_evaluation_score_job",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "job_id",
            "metric",
            name="uq_evaluation_score_job_metric",
        ),
        CheckConstraint(
            "metric IN ('exact_match', 'token_f1', "
            "'semantic_similarity', 'llm_judge')",
            name="ck_evaluation_score_metric",
        ),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 1)",
            name="ck_evaluation_score_range",
        ),
        CheckConstraint(
            "(score IS NULL) <> (error_code IS NULL)",
            name="ck_evaluation_score_outcome",
        ),
        Index(
            "ix_evaluation_scores_experiment_model_metric",
            "experiment_id",
            "experiment_model_id",
            "metric",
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

    metric: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    error_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    scorer_version: Mapped[str] = mapped_column(
        String(20),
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
