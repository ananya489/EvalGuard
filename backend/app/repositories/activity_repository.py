import uuid

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.activity_event import ActivityEvent


class ActivityRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _filtered(
        statement: Select,
        project_id: uuid.UUID | None,
        experiment_id: uuid.UUID | None,
        event_type: str | None,
        severity: str | None,
    ) -> Select:

        if project_id is not None:
            statement = statement.where(ActivityEvent.project_id == project_id)
        if experiment_id is not None:
            statement = statement.where(ActivityEvent.experiment_id == experiment_id)
        if event_type is not None:
            statement = statement.where(ActivityEvent.event_type == event_type)
        if severity is not None:
            statement = statement.where(ActivityEvent.severity == severity)

        return statement

    def list(
        self,
        limit: int,
        offset: int,
        project_id: uuid.UUID | None = None,
        experiment_id: uuid.UUID | None = None,
        event_type: str | None = None,
        severity: str | None = None,
    ) -> list[ActivityEvent]:

        statement = self._filtered(
            select(ActivityEvent), project_id, experiment_id, event_type, severity
        ).order_by(
            ActivityEvent.occurred_at.desc(),
            ActivityEvent.id.desc(),
        ).limit(limit).offset(offset)

        return list(self.db.scalars(statement))

    def count(
        self,
        project_id: uuid.UUID | None = None,
        experiment_id: uuid.UUID | None = None,
        event_type: str | None = None,
        severity: str | None = None,
    ) -> int:

        statement = self._filtered(
            select(func.count()).select_from(ActivityEvent),
            project_id, experiment_id, event_type, severity,
        )

        return self.db.execute(statement).scalar_one()
