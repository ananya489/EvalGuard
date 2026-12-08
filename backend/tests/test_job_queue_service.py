"""Worker-facing queue operations: claim, heartbeat, report, retry, recover."""

import random
import uuid

import pytest

from sqlalchemy import func, update

from app.constants.experiment import ExperimentStatus
from app.constants.job import LEASE_EXPIRED_ERROR_CODE, JobStatus
from app.core.config import settings
from app.core.exceptions import JobLeaseLostError, ResourceNotFoundError
from app.models.evaluation_job import EvaluationJob
from app.models.experiment import Experiment
from app.services.experiment_service import ExperimentService
from app.services.job_queue_service import JobQueueService


def _job(db_session, job_id):

    job = db_session.get(EvaluationJob, job_id)
    db_session.refresh(job)

    return job


def _experiment(db_session, experiment_id):

    experiment = db_session.get(Experiment, experiment_id)
    db_session.refresh(experiment)

    return experiment


def _expire_lease(db_session, job_id):

    db_session.execute(
        update(EvaluationJob)
        .where(EvaluationJob.id == job_id)
        .values(lease_expires_at=func.now() - func.make_interval(0, 0, 0, 0, 0, 0, 1))
    )
    db_session.flush()


# Claiming

def test_claim_leases_job(db_session, queue_service, queued_experiment):

    claimed = queue_service.claim_jobs("worker-1")

    assert len(claimed) == 1

    handle = claimed[0]
    job = _job(db_session, handle.id)

    assert job.status == JobStatus.RUNNING
    assert job.worker_id == "worker-1"
    assert job.lease_token == handle.lease_token
    assert job.attempt_count == 1
    assert job.started_at is not None
    assert job.lease_expires_at > job.heartbeat_at

    experiment = _experiment(db_session, queued_experiment.id)

    assert experiment.status == ExperimentStatus.RUNNING
    assert experiment.started_at is not None


def test_claim_batch_is_disjoint_and_bounded(queue_service, queued_experiment):

    first = queue_service.claim_jobs("worker-1", limit=5)
    second = queue_service.claim_jobs("worker-2", limit=5)

    assert len(first) == 2
    assert second == []
    assert len({job.lease_token for job in first}) == 2


def test_claim_respects_priority(db_session, queue_service, queued_experiment):

    jobs = ExperimentService(db_session).list_jobs(queued_experiment.id)
    preferred = jobs.items[-1].id

    db_session.execute(
        update(EvaluationJob)
        .where(EvaluationJob.id == preferred)
        .values(priority=10)
    )
    db_session.flush()

    claimed = queue_service.claim_jobs("worker-1")

    assert claimed[0].id == preferred


def test_claim_skips_future_jobs(db_session, queue_service, queued_experiment):

    db_session.execute(
        update(EvaluationJob)
        .where(EvaluationJob.experiment_id == queued_experiment.id)
        .values(available_at=func.now() + func.make_interval(0, 0, 0, 0, 1))
    )
    db_session.flush()

    assert queue_service.claim_jobs("worker-1") == []


def test_draft_experiment_has_nothing_to_claim(queue_service, created_experiment):

    assert queue_service.claim_jobs("worker-1") == []


@pytest.mark.parametrize("worker_id", ["", "   ", "x" * 101])
def test_claim_rejects_invalid_worker_id(queue_service, worker_id):

    with pytest.raises(ValueError):
        queue_service.claim_jobs(worker_id)


@pytest.mark.parametrize("limit", [0, 101])
def test_claim_rejects_invalid_limit(queue_service, limit):

    with pytest.raises(ValueError):
        queue_service.claim_jobs("worker-1", limit=limit)


# Heartbeats and fencing

def test_heartbeat_extends_lease(queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    expires_at = queue_service.heartbeat(handle.id, handle.lease_token)

    assert expires_at >= handle.lease_expires_at


def test_heartbeat_with_stale_token_rejected(queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    with pytest.raises(JobLeaseLostError):
        queue_service.heartbeat(handle.id, uuid.uuid4())


def test_report_for_unknown_job_is_not_found(queue_service):

    with pytest.raises(ResourceNotFoundError):
        queue_service.complete_job(uuid.uuid4(), uuid.uuid4())


# Completion

def test_complete_job_and_finalize_experiment(
    db_session,
    queue_service,
    queued_experiment,
):

    first, second = queue_service.claim_jobs("worker-1", limit=2)

    queue_service.complete_job(first.id, first.lease_token)

    job = _job(db_session, first.id)

    assert job.status == JobStatus.SUCCEEDED
    assert job.completed_at is not None
    assert job.lease_token is None
    assert job.worker_id is None
    assert _experiment(db_session, queued_experiment.id).status == "running"

    queue_service.complete_job(second.id, second.lease_token)

    experiment = _experiment(db_session, queued_experiment.id)

    assert experiment.status == ExperimentStatus.COMPLETED
    assert experiment.completed_at is not None


def test_duplicate_completion_rejected(queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    queue_service.complete_job(handle.id, handle.lease_token)

    with pytest.raises(JobLeaseLostError):
        queue_service.complete_job(handle.id, handle.lease_token)


# Failure and retry

def test_retryable_failure_requeues(db_session, queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    result = queue_service.fail_job(
        handle.id,
        handle.lease_token,
        error_code="LLMTimeoutError",
        error_message="Model provider request timed out",
        retryable=True,
    )

    job = _job(db_session, handle.id)

    assert result == JobStatus.QUEUED
    assert job.status == JobStatus.QUEUED
    assert job.attempt_count == 1
    assert job.lease_token is None
    assert job.completed_at is None
    assert job.last_error_code == "LLMTimeoutError"

    # ZeroRandom gives zero delay, so the job is claimable again.
    retried = queue_service.claim_jobs("worker-2", limit=2)

    assert handle.id in {job.id for job in retried}
    assert _job(db_session, handle.id).attempt_count == 2


def test_non_retryable_failure_is_terminal(
    db_session,
    queue_service,
    queued_experiment,
):

    failing, other = queue_service.claim_jobs("worker-1", limit=2)

    result = queue_service.fail_job(
        failing.id,
        failing.lease_token,
        error_code="LLMAuthenticationError",
        error_message="Upstream provider authentication failed",
        retryable=False,
    )

    assert result == JobStatus.FAILED
    assert _job(db_session, failing.id).completed_at is not None

    queue_service.complete_job(other.id, other.lease_token)

    # Job-level failures still let the experiment complete.
    assert _experiment(db_session, queued_experiment.id).status == "completed"


def test_retries_exhausted_become_failed(db_session, queue_service, queued_experiment):

    target = queue_service.claim_jobs("worker-1")[0].id
    status = None

    for attempt in range(1, settings.JOB_MAX_ATTEMPTS + 1):

        if attempt > 1:
            handles = queue_service.claim_jobs("worker-1", limit=2)
            handle = next(h for h in handles if h.id == target)
        else:
            job = _job(db_session, target)
            handle = type("Handle", (), {
                "id": job.id,
                "lease_token": job.lease_token,
            })

        status = queue_service.fail_job(
            handle.id,
            handle.lease_token,
            error_code="LLMRateLimitError",
            error_message="rate limited",
            retryable=True,
        )

    job = _job(db_session, target)

    assert status == JobStatus.FAILED
    assert job.attempt_count == settings.JOB_MAX_ATTEMPTS


def test_error_details_are_truncated(db_session, queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    queue_service.fail_job(
        handle.id,
        handle.lease_token,
        error_code="E" * 80,
        error_message="m" * 5000,
        retryable=False,
    )

    job = _job(db_session, handle.id)

    assert len(job.last_error_code) == 50
    assert len(job.last_error) == 1000


def test_retry_delay_uses_capped_full_jitter(db_session):

    service = JobQueueService(db_session, rng=random.Random(7))

    for attempt in range(1, 12):

        ceiling = min(
            settings.JOB_RETRY_MAX_SECONDS,
            settings.JOB_RETRY_BASE_SECONDS * 2 ** (attempt - 1),
        )

        delay = service.retry_delay_seconds(attempt)

        assert 0 <= delay <= ceiling


# Recovery

def test_recover_expired_lease_requeues(db_session, queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    _expire_lease(db_session, handle.id)

    result = queue_service.recover_expired_leases()

    job = _job(db_session, handle.id)

    assert result.requeued == 1
    assert result.failed == 0
    assert job.status == JobStatus.QUEUED
    assert job.last_error_code == LEASE_EXPIRED_ERROR_CODE

    # The original holder is fenced out.
    with pytest.raises(JobLeaseLostError):
        queue_service.complete_job(handle.id, handle.lease_token)


def test_recover_exhausted_job_fails(db_session, queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    db_session.execute(
        update(EvaluationJob)
        .where(EvaluationJob.id == handle.id)
        .values(max_attempts=1)
    )
    _expire_lease(db_session, handle.id)

    result = queue_service.recover_expired_leases()

    assert result.failed == 1
    assert _job(db_session, handle.id).status == JobStatus.FAILED


def test_recover_ignores_live_leases(queue_service, queued_experiment):

    queue_service.claim_jobs("worker-1")

    result = queue_service.recover_expired_leases()

    assert result.requeued == 0
    assert result.failed == 0


def test_recovery_can_complete_experiment(db_session, queue_service, queued_experiment):

    first, second = queue_service.claim_jobs("worker-1", limit=2)

    queue_service.complete_job(first.id, first.lease_token)

    db_session.execute(
        update(EvaluationJob)
        .where(EvaluationJob.id == second.id)
        .values(max_attempts=1)
    )
    _expire_lease(db_session, second.id)

    queue_service.recover_expired_leases()

    assert _experiment(db_session, queued_experiment.id).status == "completed"


# Cancellation interplay

def test_cancel_running_experiment_fences_workers(
    db_session,
    queue_service,
    queued_experiment,
):

    handle = queue_service.claim_jobs("worker-1")[0]

    ExperimentService(db_session).cancel_experiment(queued_experiment.id)

    job = _job(db_session, handle.id)

    assert job.status == JobStatus.CANCELLED
    assert job.lease_token is None

    with pytest.raises(JobLeaseLostError):
        queue_service.complete_job(handle.id, handle.lease_token)

    with pytest.raises(JobLeaseLostError):
        queue_service.heartbeat(handle.id, handle.lease_token)

    assert queue_service.claim_jobs("worker-2") == []
