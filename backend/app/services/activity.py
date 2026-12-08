"""Record activity events inside the caller's transaction.

``record_event`` only adds the row to the session; it is persisted by the
caller's commit and discarded by its rollback, so an event never exists
without the change it describes (and vice versa).
"""

import uuid

from typing import Any

from sqlalchemy.orm import Session

from app.models.activity_event import ActivityEvent


MAX_MESSAGE_LENGTH = 500


def record_event(
    db: Session,
    *,
    event_type: str,
    action: str,
    resource_type: str,
    resource_id: uuid.UUID,
    message: str,
    severity: str = "info",
    project_id: uuid.UUID | None = None,
    experiment_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:

    db.add(
        ActivityEvent(
            event_type=event_type,
            action=action,
            severity=severity,
            resource_type=resource_type,
            resource_id=resource_id,
            project_id=project_id,
            experiment_id=experiment_id,
            message=message[:MAX_MESSAGE_LENGTH],
            details=details,
        )
    )
