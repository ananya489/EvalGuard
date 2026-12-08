import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProjectBaseline(Base):
    """The experiment a project's candidates are compared against."""

    __tablename__ = "project_baselines"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True,
    )

    experiment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("experiments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    set_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class QualityGate(Base):

    __tablename__ = "quality_gates"

    __table_args__ = (
        CheckConstraint(
            "metric IN ('correctness_min', 'pass_rate_min', "
            "'correctness_drop_max', 'latency_max_ms', "
            "'error_rate_max', 'cost_max_usd')",
            name="ck_quality_gate_metric",
        ),
        CheckConstraint(
            "threshold >= 0",
            name="ck_quality_gate_threshold",
        ),
        CheckConstraint(
            "metric NOT IN ('correctness_min', 'pass_rate_min', "
            "'error_rate_max') OR threshold <= 1",
            name="ck_quality_gate_ratio_threshold",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)

    metric: Mapped[str] = mapped_column(String(30), nullable=False)

    threshold: Mapped[float] = mapped_column(Float, nullable=False)

    enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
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
