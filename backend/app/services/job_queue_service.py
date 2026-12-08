"""Worker-facing operations on the durable PostgreSQL job queue.

Delivery is at-least-once: a job may be attempted more than once if a
worker loses its lease, so result writes (Module 8) must be idempotent.

Lock ordering: any transaction that needs both an experiment row lock and
job row locks takes the experiment lock first. Claiming locks job rows
only and updates experiment status in a separate, later transaction, so
no lock cycle can form with submission, cancellation or reporting.
"""

import random
import uuid

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.constants.experiment import ExperimentStatus
from app.constants.job import (
    LEASE_EXPIRED_ERROR_CODE,
    MAX_ERROR_CODE_LENGTH,
    MAX_JOB_ERROR_LENGTH,
    MAX_WORKER_ID_LENGTH,
    JobStatus,
)
from app.core.config import Settings, settings as default_settings
from app.core.exceptions import JobLeaseLostError, ResourceNotFoundError
from app.evaluation.scorer import ScoreOutcome
from app.llm.types import LLMResponse
from app.models.evaluation_job import EvaluationJob
from app.models.experiment import Experiment
from app.repositories.evaluation_job_repository import (
    EvaluationJobRepository,
)
from app.repositories.evaluation_result_repository import (
    EvaluationResultRepository,
)
from app.repositories.evaluation_score_repository import (
    EvaluationScoreRepository,
)
from app.repositories.experiment_repository import ExperimentRepository
from app.services.activity import record_event
from app.schemas.evaluation_job import ClaimedJob, RecoveryResult


MAX_CLAIM_BATCH = 100
MAX_RECOVERY_BATCH = 1000


class JobQueueService:

    def __init__(
        self,
        db: Session,
        settings: Settings = default_settings,
        rng: random.Random | None = None,
    ) -> None:

        self.db = db
        self.settings = settings
        self.rng = rng or random.Random()
        self.jobs = EvaluationJobRepository(db)
        self.experiments = ExperimentRepository(db)
        self.results = EvaluationResultRepository(db)
        self.scores = EvaluationScoreRepository(db)

    # Claiming

    def claim_jobs(
        self,
        worker_id: str,
        limit: int = 1,
    ) -> list[ClaimedJob]:

        worker_id = self._validate_worker_id(worker_id)

        if not 1 <= limit <= MAX_CLAIM_BATCH:
            raise ValueError(
                f"Claim limit must be between 1 and {MAX_CLAIM_BATCH}"
            )

        try:

            jobs = self.jobs.claim(
                worker_id=worker_id,
                limit=limit,
                lease_seconds=self.settings.JOB_LEASE_SECONDS,
            )

            claimed = [ClaimedJob.model_validate(job) for job in jobs]

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        if claimed:
            self._mark_experiments_running(
                {job.experiment_id for job in claimed}
            )

        return claimed

    def _mark_experiments_running(
        self,
        experiment_ids: set[uuid.UUID],
    ) -> None:
        """Move queued experiments to running after their first claim.

        A cancellation committed in between wins: the status guard makes
        this a no-op for experiments that are no longer queued.
        """

        try:

            started = self.db.execute(
                update(Experiment)
                .where(
                    Experiment.id.in_(experiment_ids),
                    Experiment.status == ExperimentStatus.QUEUED.value,
                )
                .values(
                    status=ExperimentStatus.RUNNING.value,
                    started_at=func.coalesce(
                        Experiment.started_at,
                        func.now(),
                    ),
                    updated_at=func.now(),
                )
                .returning(Experiment.id, Experiment.project_id, Experiment.name)
                .execution_options(synchronize_session="fetch")
            ).all()

            for row in started:
                record_event(
                    self.db, event_type="experiment", action="started",
                    resource_type="experiment", resource_id=row.id,
                    project_id=row.project_id, experiment_id=row.id,
                    message=f'Experiment "{row.name}" started running',
                )

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

    # Lease maintenance and reporting

    def heartbeat(
        self,
        job_id: uuid.UUID,
        lease_token: uuid.UUID,
    ) -> datetime:
        """Extend the lease. Returns the new expiry time."""

        try:

            expires_at = self.jobs.heartbeat(
                job_id=job_id,
                lease_token=lease_token,
                lease_seconds=self.settings.JOB_LEASE_SECONDS,
            )

            if expires_at is None:
                raise JobLeaseLostError()

            self.db.commit()

            return expires_at

        except Exception:
            self.db.rollback()
            raise

    def complete_job(
        self,
        job_id: uuid.UUID,
        lease_token: uuid.UUID,
        result: LLMResponse | None = None,
        scores: list[ScoreOutcome] | None = None,
    ) -> None:
        """Mark the job succeeded, storing ``result`` and ``scores`` in the
        same transaction.

        The result is only written while the caller still holds the lease,
        so a stale worker can never overwrite a newer attempt's output.
        """

        try:

            experiment, job = self._lock_held_job(job_id, lease_token)

            if result is not None:
                self.results.upsert_for_job(job, result)

            if scores:
                self.scores.upsert_for_job(job, scores)

            job.status = JobStatus.SUCCEEDED.value
            job.completed_at = func.now()
            self._release_lease(job)

            self.db.flush()

            self._finalize_experiment(experiment)

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

    def fail_job(
        self,
        job_id: uuid.UUID,
        lease_token: uuid.UUID,
        error_code: str,
        error_message: str,
        retryable: bool,
    ) -> JobStatus:
        """Record a failed attempt. Returns the job's resulting status.

        Retryable failures are requeued with backoff while attempts remain;
        everything else becomes terminally failed (dead-lettered).
        """

        try:

            experiment, job = self._lock_held_job(job_id, lease_token)

            self._record_error(job, error_code, error_message)
            self._release_lease(job)

            if retryable and job.attempt_count < job.max_attempts:
                self._requeue_with_backoff(job)
            else:
                job.status = JobStatus.FAILED.value
                job.completed_at = func.now()
                self._job_event(
                    experiment, job, "failed",
                    f"Job failed after {job.attempt_count} attempt(s): "
                    f"{job.last_error_code}",
                    severity="error",
                )

            result = JobStatus(job.status)

            self.db.flush()

            self._finalize_experiment(experiment)

            self.db.commit()

            return result

        except Exception:
            self.db.rollback()
            raise

    # Recovery

    def recover_expired_leases(
        self,
        limit: int = 100,
    ) -> RecoveryResult:
        """Requeue or fail running jobs whose lease has expired.

        Each experiment is processed in its own short transaction.
        """

        if not 1 <= limit <= MAX_RECOVERY_BATCH:
            raise ValueError(
                f"Recovery limit must be between 1 and {MAX_RECOVERY_BATCH}"
            )

        try:
            candidates = self.jobs.list_expired(limit)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        by_experiment: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)

        for job_id, experiment_id in candidates:
            by_experiment[experiment_id].append(job_id)

        requeued = 0
        failed = 0

        for experiment_id, job_ids in by_experiment.items():

            try:

                experiment = self.experiments.get_for_update(experiment_id)

                jobs = self.jobs.lock_expired(experiment_id, job_ids)

                for job in jobs:

                    self._record_error(
                        job,
                        LEASE_EXPIRED_ERROR_CODE,
                        "Worker lease expired before the job was reported",
                    )
                    self._release_lease(job)

                    if job.attempt_count < job.max_attempts:
                        self._requeue_with_backoff(job)
                        requeued += 1
                        action, severity = "lease_expired_requeued", "warning"
                    else:
                        job.status = JobStatus.FAILED.value
                        job.completed_at = func.now()
                        failed += 1
                        action, severity = "lease_expired_failed", "error"

                    if experiment is not None:
                        self._job_event(
                            experiment, job, action,
                            "Worker lease expired; job "
                            + ("requeued" if severity == "warning" else "failed"),
                            severity=severity, event_type="worker",
                        )

                self.db.flush()

                if experiment is not None:
                    self._finalize_experiment(experiment)

                self.db.commit()

            except Exception:
                self.db.rollback()
                raise

        return RecoveryResult(requeued=requeued, failed=failed)

    # Helpers

    def retry_delay_seconds(self, attempt_count: int) -> float:
        """Exponential backoff with full jitter."""

        exponent = max(attempt_count - 1, 0)

        ceiling = min(
            self.settings.JOB_RETRY_MAX_SECONDS,
            self.settings.JOB_RETRY_BASE_SECONDS * (2 ** exponent),
        )

        return self.rng.uniform(0, ceiling)

    def _lock_held_job(
        self,
        job_id: uuid.UUID,
        lease_token: uuid.UUID,
    ) -> tuple[Experiment, EvaluationJob]:
        """Lock the experiment, then the job, enforcing lease fencing."""

        experiment_id = self.jobs.get_experiment_id(job_id)

        if experiment_id is None:
            raise ResourceNotFoundError("Job not found")

        experiment = self.experiments.get_for_update(experiment_id)

        if experiment is None:
            raise ResourceNotFoundError("Experiment not found")

        job = self.jobs.lock_held_job(job_id, lease_token)

        if job is None:
            raise JobLeaseLostError()

        return experiment, job

    def _requeue_with_backoff(self, job: EvaluationJob) -> None:

        delay = self.retry_delay_seconds(job.attempt_count)

        job.status = JobStatus.QUEUED.value
        job.available_at = func.now() + timedelta(seconds=delay)

    @staticmethod
    def _release_lease(job: EvaluationJob) -> None:

        job.worker_id = None
        job.lease_token = None
        job.lease_expires_at = None

    @staticmethod
    def _record_error(
        job: EvaluationJob,
        error_code: str,
        error_message: str,
    ) -> None:

        code = (error_code or "unknown_error").strip() or "unknown_error"

        job.last_error_code = code[:MAX_ERROR_CODE_LENGTH]
        job.last_error = (error_message or "")[:MAX_JOB_ERROR_LENGTH] or None

    def _finalize_experiment(self, experiment: Experiment) -> None:
        """Advance the (already locked) experiment after a job update.

        Holding the experiment row lock serializes this check per
        experiment, so the last job to finish always observes zero active
        jobs and completes the experiment.
        """

        status = ExperimentStatus(experiment.status)

        if status not in (
            ExperimentStatus.QUEUED,
            ExperimentStatus.RUNNING,
        ):
            return

        now = datetime.now(timezone.utc)

        if status == ExperimentStatus.QUEUED:
            experiment.status = ExperimentStatus.RUNNING.value
            experiment.started_at = experiment.started_at or now

        if self.jobs.count_active(experiment.id) == 0:
            experiment.status = ExperimentStatus.COMPLETED.value
            experiment.completed_at = now

            counts = self.jobs.count_by_status(experiment.id)

            record_event(
                self.db, event_type="experiment", action="completed",
                severity="warning" if counts.get("failed") else "info",
                resource_type="experiment", resource_id=experiment.id,
                project_id=experiment.project_id, experiment_id=experiment.id,
                message=(
                    f'Experiment "{experiment.name}" completed: '
                    f'{counts.get("succeeded", 0)} succeeded, '
                    f'{counts.get("failed", 0)} failed'
                ),
                details={"jobs": counts},
            )

        self.db.flush()

    def _job_event(
        self,
        experiment: Experiment,
        job: EvaluationJob,
        action: str,
        message: str,
        severity: str,
        event_type: str = "job",
    ) -> None:

        record_event(
            self.db, event_type=event_type, action=action, severity=severity,
            resource_type="job", resource_id=job.id,
            project_id=experiment.project_id, experiment_id=experiment.id,
            message=message,
            details={
                "attempt_count": job.attempt_count,
                "max_attempts": job.max_attempts,
                "error_code": job.last_error_code,
            },
        )

    @staticmethod
    def _validate_worker_id(worker_id: str) -> str:

        value = (worker_id or "").strip()

        if not value or len(value) > MAX_WORKER_ID_LENGTH:
            raise ValueError(
                "Worker id must be 1 to "
                f"{MAX_WORKER_ID_LENGTH} characters"
            )

        return value
