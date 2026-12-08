import uuid

from datetime import datetime, timedelta

from sqlalchemy import (
    Integer,
    SmallInteger,
    String,
    Uuid,
    func,
    insert,
    literal,
    select,
    true,
    update,
)
from sqlalchemy.orm import Session

from app.constants.job import ACTIVE_JOB_STATUSES, JobStatus
from app.models.evaluation_job import EvaluationJob
from app.models.experiment_model import ExperimentModel
from app.models.test_case import TestCase


ACTIVE_STATUS_VALUES = [status.value for status in ACTIVE_JOB_STATUSES]


class EvaluationJobRepository:
    """Persistence for evaluation jobs.

    Repositories flush but never commit; services own transactions.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    # Submission

    def create_for_experiment(
        self,
        experiment_id: uuid.UUID,
        dataset_version_id: uuid.UUID,
        max_attempts: int,
        priority: int = 0,
    ) -> int:
        """Insert one queued job per (model snapshot, test case) pair.

        Runs as a single INSERT ... SELECT and returns the inserted row count.
        """

        source = (
            select(
                func.gen_random_uuid(),
                literal(experiment_id, Uuid()),
                ExperimentModel.id,
                TestCase.id,
                literal(dataset_version_id, Uuid()),
                literal(JobStatus.QUEUED.value, String()),
                literal(priority, SmallInteger()),
                literal(0, Integer()),
                literal(max_attempts, Integer()),
            )
            .select_from(ExperimentModel)
            .join(TestCase, true())
            .where(
                ExperimentModel.experiment_id == experiment_id,
                TestCase.dataset_version_id == dataset_version_id,
            )
        )

        statement = insert(EvaluationJob.__table__).from_select(
            [
                "id",
                "experiment_id",
                "experiment_model_id",
                "test_case_id",
                "dataset_version_id",
                "status",
                "priority",
                "attempt_count",
                "max_attempts",
            ],
            source,
        )

        # rowcount is not reliably reported for INSERT ... SELECT, so count
        # the RETURNING rows inside the same statement instead:
        # WITH inserted AS (INSERT ... RETURNING id) SELECT count(*) ...
        inserted = statement.returning(
            EvaluationJob.__table__.c.id
        ).cte("inserted")

        return self.db.execute(
            select(func.count()).select_from(inserted)
        ).scalar_one()

    # Worker operations

    def claim(
        self,
        worker_id: str,
        limit: int,
        lease_seconds: int,
    ) -> list[EvaluationJob]:
        """Atomically lease up to ``limit`` available queued jobs.

        ``FOR UPDATE SKIP LOCKED`` lets concurrent workers claim disjoint
        jobs without blocking one another.
        """

        claimable = (
            select(EvaluationJob.id)
            .where(
                EvaluationJob.status == JobStatus.QUEUED.value,
                EvaluationJob.available_at <= func.now(),
            )
            .order_by(
                EvaluationJob.priority.desc(),
                EvaluationJob.available_at,
                EvaluationJob.created_at,
                EvaluationJob.id,
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
            .cte("claimable")
        )

        statement = (
            update(EvaluationJob)
            .where(EvaluationJob.id == claimable.c.id)
            .values(
                status=JobStatus.RUNNING.value,
                worker_id=worker_id,
                lease_token=func.gen_random_uuid(),
                lease_expires_at=(
                    func.now() + timedelta(seconds=lease_seconds)
                ),
                heartbeat_at=func.now(),
                attempt_count=EvaluationJob.attempt_count + 1,
                started_at=func.coalesce(
                    EvaluationJob.started_at,
                    func.now(),
                ),
                updated_at=func.now(),
            )
            .returning(EvaluationJob)
            .execution_options(
                synchronize_session=False,
                populate_existing=True,
            )
        )

        return list(self.db.scalars(statement).all())

    def heartbeat(
        self,
        job_id: uuid.UUID,
        lease_token: uuid.UUID,
        lease_seconds: int,
    ) -> datetime | None:
        """Extend a held lease. Returns the new expiry, or None if not held."""

        statement = (
            update(EvaluationJob)
            .where(
                EvaluationJob.id == job_id,
                EvaluationJob.lease_token == lease_token,
                EvaluationJob.status == JobStatus.RUNNING.value,
            )
            .values(
                lease_expires_at=(
                    func.now() + timedelta(seconds=lease_seconds)
                ),
                heartbeat_at=func.now(),
                updated_at=func.now(),
            )
            .returning(EvaluationJob.lease_expires_at)
            .execution_options(synchronize_session=False)
        )

        return self.db.execute(statement).scalar_one_or_none()

    def get_experiment_id(
        self,
        job_id: uuid.UUID,
    ) -> uuid.UUID | None:

        return self.db.execute(
            select(EvaluationJob.experiment_id).where(
                EvaluationJob.id == job_id
            )
        ).scalar_one_or_none()

    def lock_held_job(
        self,
        job_id: uuid.UUID,
        lease_token: uuid.UUID,
    ) -> EvaluationJob | None:
        """Lock a running job only if the caller's lease token is current."""

        statement = (
            select(EvaluationJob)
            .where(
                EvaluationJob.id == job_id,
                EvaluationJob.lease_token == lease_token,
                EvaluationJob.status == JobStatus.RUNNING.value,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(statement).scalar_one_or_none()

    # Recovery

    def list_expired(
        self,
        limit: int,
    ) -> list[tuple[uuid.UUID, uuid.UUID]]:
        """Return (job_id, experiment_id) for running jobs past their lease."""

        statement = (
            select(EvaluationJob.id, EvaluationJob.experiment_id)
            .where(
                EvaluationJob.status == JobStatus.RUNNING.value,
                EvaluationJob.lease_expires_at < func.now(),
            )
            .order_by(
                EvaluationJob.lease_expires_at,
                EvaluationJob.id,
            )
            .limit(limit)
        )

        return [
            (row.id, row.experiment_id)
            for row in self.db.execute(statement)
        ]

    def lock_expired(
        self,
        experiment_id: uuid.UUID,
        job_ids: list[uuid.UUID],
    ) -> list[EvaluationJob]:
        """Lock the given jobs if they are still running with an expired lease."""

        statement = (
            select(EvaluationJob)
            .where(
                EvaluationJob.id.in_(job_ids),
                EvaluationJob.experiment_id == experiment_id,
                EvaluationJob.status == JobStatus.RUNNING.value,
                EvaluationJob.lease_expires_at < func.now(),
            )
            .order_by(EvaluationJob.id)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )

        return list(self.db.scalars(statement).all())

    # Experiment-level operations

    def cancel_active_for_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> None:
        """Cancel every queued or running job and revoke running leases."""

        statement = (
            update(EvaluationJob)
            .where(
                EvaluationJob.experiment_id == experiment_id,
                EvaluationJob.status.in_(ACTIVE_STATUS_VALUES),
            )
            .values(
                status=JobStatus.CANCELLED.value,
                worker_id=None,
                lease_token=None,
                lease_expires_at=None,
                completed_at=func.now(),
                updated_at=func.now(),
            )
            .execution_options(synchronize_session="fetch")
        )

        self.db.execute(statement)

    def count_active(
        self,
        experiment_id: uuid.UUID,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(EvaluationJob)
            .where(
                EvaluationJob.experiment_id == experiment_id,
                EvaluationJob.status.in_(ACTIVE_STATUS_VALUES),
            )
        )

        return self.db.execute(statement).scalar_one()

    def count_by_status(
        self,
        experiment_id: uuid.UUID,
    ) -> dict[str, int]:

        statement = (
            select(EvaluationJob.status, func.count())
            .where(EvaluationJob.experiment_id == experiment_id)
            .group_by(EvaluationJob.status)
        )

        return {
            status: count
            for status, count in self.db.execute(statement)
        }

    def list(
        self,
        experiment_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
        status: JobStatus | None = None,
    ) -> list[EvaluationJob]:

        statement = select(EvaluationJob).where(
            EvaluationJob.experiment_id == experiment_id
        )

        if status is not None:
            statement = statement.where(
                EvaluationJob.status == status.value
            )

        statement = (
            statement
            .order_by(
                EvaluationJob.created_at,
                EvaluationJob.id,
            )
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())

    def count(
        self,
        experiment_id: uuid.UUID,
        status: JobStatus | None = None,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(EvaluationJob)
            .where(EvaluationJob.experiment_id == experiment_id)
        )

        if status is not None:
            statement = statement.where(
                EvaluationJob.status == status.value
            )

        return self.db.execute(statement).scalar_one()
