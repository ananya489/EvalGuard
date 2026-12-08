import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ActivityEvent(Base):
    """Append-only audit trail of changes and execution milestones.

    Resource ids are deliberately not foreign keys, so the trail outlives
    deleted projects, datasets and draft experiments.
    """

    __tablename__ = "activity_events"

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('project', 'dataset', 'model', "
            "'experiment', 'job', 'worker', 'auth')",
            name="ck_activity_event_type",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error')",
            name="ck_activity_event_severity",
        ),
        Index("ix_activity_events_occurred", "occurred_at", "id"),
        Index("ix_activity_events_project", "project_id", "occurred_at"),
        Index("ix_activity_events_experiment", "experiment_id", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(String(30), nullable=False)

    action: Mapped[str] = mapped_column(String(50), nullable=False)

    severity: Mapped[str] = mapped_column(String(10), nullable=False)

    resource_type: Mapped[str] = mapped_column(String(30), nullable=False)

    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    experiment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    message: Mapped[str] = mapped_column(String(500), nullable=False)

    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )
