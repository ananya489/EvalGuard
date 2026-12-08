"""Queue behaviour under real concurrency.

These tests commit data and use one independent Session per thread, so
row locks, SKIP LOCKED and lease fencing are exercised across separate
database transactions rather than within a shared savepoint.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from sqlalchemy import func, select, update

from app.constants.job import JobStatus
from app.core.exceptions import ConflictError, JobLeaseLostError
from app.models.evaluation_job import EvaluationJob
from app.models.experiment import Experiment
from app.services.experiment_service import ExperimentService
from app.services.job_queue_service import JobQueueService

from tests.conftest import CASE_COUNT, ZeroRandom, committed_session as _session


TIMEOUT = 30


def _run_concurrently(count, task):

    barrier = Barrier(count)

    def wrapped(index):
        barrier.wait(timeout=TIMEOUT)
        return task(index)

    with ThreadPoolExecutor(max_workers=count) as pool:
        futures = [pool.submit(wrapped, index) for index in range(count)]
        return [future.result(timeout=TIMEOUT) for future in futures]


def _outcome(call):

    try:
        call()
        return "ok"
    except (ConflictError, JobLeaseLostError) as exc:
        return type(exc).__name__


def _statuses(engine, experiment_id):

    with _session(engine) as db:

        experiment = db.get(Experiment, experiment_id)

        rows = db.execute(
            select(EvaluationJob.status, func.count())
            .where(EvaluationJob.experiment_id == experiment_id)
            .group_by(EvaluationJob.status)
        ).all()

        return experiment.status, dict(rows)


def test_concurrent_submission_creates_jobs_once(
    test_engine,
    committed_experiment,
):

    def submit(_):
        with _session(test_engine) as db:
            return _outcome(
                lambda: ExperimentService(db).submit_experiment(
                    committed_experiment
                )
            )

    results = _run_concurrently(4, submit)

    assert results.count("ok") == 1
    assert results.count("ConflictError") == 3

    status, counts = _statuses(test_engine, committed_experiment)

    assert status == "queued"
    assert counts == {"queued": CASE_COUNT}


def test_concurrent_workers_claim_disjoint_jobs(
    test_engine,
    submitted_experiment,
):

    def claim(index):
        with _session(test_engine) as db:
            jobs = JobQueueService(db).claim_jobs(
                f"worker-{index}",
                limit=6,
            )
            return [job.id for job in jobs]

    batches = _run_concurrently(4, claim)
    claimed = [job_id for batch in batches for job_id in batch]

    assert len(claimed) == CASE_COUNT
    assert len(set(claimed)) == CASE_COUNT

    status, counts = _statuses(test_engine, submitted_experiment)

    assert status == "running"
    assert counts == {"running": CASE_COUNT}


def test_concurrent_completions_finalize_experiment(
    test_engine,
    submitted_experiment,
):

    with _session(test_engine) as db:
        handles = JobQueueService(db).claim_jobs("worker", limit=CASE_COUNT)

    def complete(index):
        handle = handles[index]
        with _session(test_engine) as db:
            JobQueueService(db).complete_job(handle.id, handle.lease_token)
        return "ok"

    results = _run_concurrently(len(handles), complete)

    assert results == ["ok"] * CASE_COUNT

    status, counts = _statuses(test_engine, submitted_experiment)

    assert status == "completed"
    assert counts == {"succeeded": CASE_COUNT}


def test_stale_worker_cannot_overwrite_reclaimed_job(
    test_engine,
    submitted_experiment,
):

    with _session(test_engine) as db:
        stale = JobQueueService(db).claim_jobs("worker-a")[0]

    with _session(test_engine) as db:
        db.execute(
            update(EvaluationJob)
            .where(EvaluationJob.id == stale.id)
            .values(lease_expires_at=func.now() - func.make_interval(0, 0, 0, 0, 0, 1))
        )
        db.commit()

    with _session(test_engine) as db:
        assert JobQueueService(db, rng=ZeroRandom()).recover_expired_leases().requeued == 1

    with _session(test_engine) as db:
        fresh = next(
            job
            for job in JobQueueService(db).claim_jobs("worker-b", limit=CASE_COUNT)
            if job.id == stale.id
        )

    assert fresh.lease_token != stale.lease_token
    assert fresh.attempt_count == 2

    with _session(test_engine) as db:
        with pytest.raises(JobLeaseLostError):
            JobQueueService(db).complete_job(stale.id, stale.lease_token)

    with _session(test_engine) as db:
        JobQueueService(db).complete_job(fresh.id, fresh.lease_token)

    with _session(test_engine) as db:
        job = db.get(EvaluationJob, stale.id)
        assert job.status == JobStatus.SUCCEEDED
        assert job.attempt_count == 2


def test_cancel_races_with_completions_without_deadlock(
    test_engine,
    submitted_experiment,
):

    with _session(test_engine) as db:
        handles = JobQueueService(db).claim_jobs("worker", limit=CASE_COUNT)

    def act(index):
        with _session(test_engine) as db:
            if index == 0:
                return _outcome(
                    lambda: ExperimentService(db).cancel_experiment(
                        submitted_experiment
                    )
                )
            handle = handles[index]
            return _outcome(
                lambda: JobQueueService(db).complete_job(
                    handle.id,
                    handle.lease_token,
                )
            )

    results = _run_concurrently(8, act)

    assert results[0] in {"ok", "ConflictError"}
    assert set(results[1:]) <= {"ok", "JobLeaseLostError"}

    status, counts = _statuses(test_engine, submitted_experiment)

    assert status == "cancelled"
    assert counts.get("running", 0) == 0
    assert counts.get("queued", 0) == 0
    assert sum(counts.values()) == CASE_COUNT
