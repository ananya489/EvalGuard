import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.job import JobStatus
from app.db.base import Base


class EvaluationJob(Base):
    """One unit of work: one test case evaluated by one model snapshot.

    Composite foreign keys guarantee that the model snapshot belongs to
    the job's experiment and that the test case belongs to the
    experiment's dataset version.
    """

    __tablename__ = "evaluation_jobs"

    __table_args__ = (
        ForeignKeyConstraint(
            ["experiment_id", "dataset_version_id"],
            ["experiments.id", "experiments.dataset_version_id"],
            name="fk_evaluation_job_experiment",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["experiment_model_id", "experiment_id"],
            ["experiment_models.id", "experiment_models.experiment_id"],
            name="fk_evaluation_job_experiment_model",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["test_case_id", "dataset_version_id"],
            ["test_cases.id", "test_cases.dataset_version_id"],
            name="fk_evaluation_job_test_case",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "experiment_id",
            "experiment_model_id",
            "test_case_id",
            name="uq_evaluation_job_identity",
        ),
        # Target of the evaluation_results composite foreign key.
        UniqueConstraint(
            "id",
            "experiment_id",
            "experiment_model_id",
            "test_case_id",
            name="uq_evaluation_job_result_target",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', "
            "'failed', 'cancelled')",
            name="ck_evaluation_job_status",
        ),
        CheckConstraint(
            "priority BETWEEN -1000 AND 1000",
            name="ck_evaluation_job_priority",
        ),
        CheckConstraint(
            "max_attempts BETWEEN 1 AND 10",
            name="ck_evaluation_job_max_attempts",
        ),
        CheckConstraint(
            "attempt_count >= 0 AND attempt_count <= max_attempts",
            name="ck_evaluation_job_attempt_count",
        ),
        CheckConstraint(
            "(status = 'running' AND worker_id IS NOT NULL "
            "AND lease_token IS NOT NULL "
            "AND lease_expires_at IS NOT NULL "
            "AND attempt_count >= 1) "
            "OR (status <> 'running' AND worker_id IS NULL "
            "AND lease_token IS NULL "
            "AND lease_expires_at IS NULL)",
            name="ck_evaluation_job_lease_state",
        ),
        CheckConstraint(
            "(status IN ('succeeded', 'failed', 'cancelled')) "
            "= (completed_at IS NOT NULL)",
            name="ck_evaluation_job_completed_at",
        ),
        # Matches the claim ordering: priority DESC, available_at, created_at.
        Index(
            "ix_evaluation_jobs_claim",
            text("priority DESC"),
            "available_at",
            "created_at",
            postgresql_where=text("status = 'queued'"),
        ),
        Index(
            "ix_evaluation_jobs_lease_expiry",
            "lease_expires_at",
            postgresql_where=text("status = 'running'"),
        ),
        Index(
            "ix_evaluation_jobs_experiment_status",
            "experiment_id",
            "status",
        ),
        Index(
            "ix_evaluation_jobs_test_case_id",
            "test_case_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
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

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default=JobStatus.QUEUED.value,
        server_default=text("'queued'"),
        nullable=False,
    )

    priority: Mapped[int] = mapped_column(
        SmallInteger,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    attempt_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    worker_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    lease_token: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_error_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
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
