"""Queue behaviour under real concurrency.

These tests commit data and use one independent Session per thread, so
row locks, SKIP LOCKED and lease fencing are exercised across separate
database transactions rather than within a shared savepoint.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.constants.job import JobStatus
from app.core.exceptions import ConflictError, JobLeaseLostError
from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.evaluation_job import EvaluationJob
from app.models.experiment import Experiment
from app.models.llm_model import LLMModel
from app.models.project import Project
from app.models.test_case import TestCase as DatasetCase
from app.schemas.experiment import ExperimentCreate
from app.services.experiment_service import ExperimentService
from app.services.job_queue_service import JobQueueService

from tests.conftest import ZeroRandom


CASE_COUNT = 20
TIMEOUT = 30


def _session(engine):

    return Session(engine, expire_on_commit=False)


@pytest.fixture
def committed_experiment(test_engine):
    """Commit a draft experiment with CASE_COUNT cases and one model."""

    with _session(test_engine) as db:

        project = Project(name=f"Queue Concurrency {uuid4().hex[:8]}")
        db.add(project)
        db.flush()

        dataset = Dataset(project_id=project.id, name="Queue Dataset")
        db.add(dataset)
        db.flush()

        version = DatasetVersion(
            dataset_id=dataset.id,
            version_number=1,
            source_format="json",
            checksum="c" * 64,
            test_case_count=CASE_COUNT,
        )
        db.add(version)
        db.flush()

        db.add_all([
            DatasetCase(
                dataset_version_id=version.id,
                input=f"Question {position}",
                expected_output=f"Answer {position}",
                position=position,
            )
            for position in range(1, CASE_COUNT + 1)
        ])

        model = LLMModel(
            name="Concurrency Model",
            provider="ollama",
            model_identifier=f"test-{uuid4().hex}",
            is_active=True,
        )
        db.add(model)
        db.commit()

        project_id = project.id
        model_id = model.id

        experiment = ExperimentService(db).create_experiment(
            project_id=project_id,
            data=ExperimentCreate(
                name="Concurrency Experiment",
                dataset_version_id=version.id,
                models=[{"llm_model_id": model_id}],
                metrics=["exact_match"],
            ),
        )

    try:
        yield experiment.id

    finally:

        with _session(test_engine) as db:

            experiment_ids = select(Experiment.id).where(
                Experiment.project_id == project_id
            )
            dataset_ids = select(Dataset.id).where(
                Dataset.project_id == project_id
            )
            version_ids = select(DatasetVersion.id).where(
                DatasetVersion.dataset_id.in_(dataset_ids)
            )

            db.execute(
                delete(EvaluationJob).where(
                    EvaluationJob.experiment_id.in_(experiment_ids)
                )
            )
            db.execute(
                delete(Experiment).where(
                    Experiment.project_id == project_id
                )
            )
            db.execute(
                delete(DatasetCase).where(
                    DatasetCase.dataset_version_id.in_(version_ids)
                )
            )
            db.execute(
                delete(DatasetVersion).where(
                    DatasetVersion.dataset_id.in_(dataset_ids)
                )
            )
            db.execute(
                delete(Dataset).where(Dataset.project_id == project_id)
            )
            db.execute(delete(Project).where(Project.id == project_id))
            db.execute(delete(LLMModel).where(LLMModel.id == model_id))
            db.commit()


@pytest.fixture
def submitted_experiment(test_engine, committed_experiment):

    with _session(test_engine) as db:
        ExperimentService(db).submit_experiment(committed_experiment)

    return committed_experiment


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
