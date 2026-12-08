"""Background worker pool (Module 7). Uses a fake adapter; no provider calls."""

import time
import uuid

from decimal import Decimal

import pytest

from sqlalchemy import func, select, update
from sqlalchemy.orm import sessionmaker

from app.constants.job import JobStatus
from app.core.exceptions import JobLeaseLostError
from app.llm.base import BaseLLMAdapter
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMRateLimitError,
)
from app.llm.types import LLMResponse, TokenUsage
from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_result import EvaluationResult
from app.models.experiment import Experiment
from app.models.experiment_model import ExperimentModel
from app.models.llm_model import LLMModel
from app.repositories.evaluation_result_repository import (
    EvaluationResultRepository,
)
from app.services.experiment_service import ExperimentService
from app.services.job_queue_service import JobQueueService
from app.worker.__main__ import parse_args
from app.worker.context import build_prompt, load_job_context
from app.worker.executor import JobExecutor, JobOutcome, LeaseHeartbeat
from app.worker.pool import WorkerPool

from tests.conftest import CASE_COUNT, committed_session


WAIT_SECONDS = 15


class FakeAdapter(BaseLLMAdapter):
    """Echo adapter. ``behaviour`` may raise or delay per request."""

    def __init__(self, model_identifier, behaviour=None):
        super().__init__(model_identifier)
        self.behaviour = behaviour

    @property
    def provider(self):
        return "ollama"

    def generate(self, request):

        if self.behaviour is not None:
            self.behaviour(request)

        return LLMResponse(
            provider="ollama",
            model_identifier=self.model_identifier,
            text=f"echo: {request.prompt}",
            usage=TokenUsage(
                input_tokens=1_000,
                output_tokens=500,
                total_tokens=1_500,
            ),
            latency_ms=12.5,
            finish_reason="stop",
            provider_request_id="req-1",
        )


def adapter_factory(behaviour=None):

    calls = []

    def factory(provider, model_identifier):
        calls.append((provider, model_identifier))
        return FakeAdapter(model_identifier, behaviour)

    factory.calls = calls

    return factory


@pytest.fixture
def session_factory(test_engine):

    return sessionmaker(bind=test_engine, expire_on_commit=False)


def make_executor(session_factory, behaviour=None, **kwargs):

    return JobExecutor(
        session_factory=session_factory,
        worker_id=f"test-worker-{uuid.uuid4().hex[:6]}",
        adapter_factory=kwargs.pop("factory", adapter_factory(behaviour)),
        **kwargs,
    )


def job_rows(engine, experiment_id):

    with committed_session(engine) as db:
        return list(
            db.scalars(
                select(EvaluationJob).where(
                    EvaluationJob.experiment_id == experiment_id
                )
            )
        )


def experiment_status(engine, experiment_id):

    with committed_session(engine) as db:
        return db.get(Experiment, experiment_id).status


def result_count(engine, experiment_id):

    with committed_session(engine) as db:
        return db.execute(
            select(func.count())
            .select_from(EvaluationResult)
            .where(EvaluationResult.experiment_id == experiment_id)
        ).scalar_one()


def wait_for(predicate, timeout=WAIT_SECONDS):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)

    return False


# Prompt and context

def test_build_prompt_without_context():

    assert build_prompt("What is TCP?", None) == "What is TCP?"
    assert build_prompt("What is TCP?", "   ") == "What is TCP?"


def test_build_prompt_with_context():

    prompt = build_prompt("What is TCP?", "Networking notes")

    assert prompt == "Context:\nNetworking notes\n\nQuestion:\nWhat is TCP?"


def test_context_uses_snapshot_not_registry(
    db_session,
    experiment_resources,
    queued_experiment,
):

    model = db_session.get(LLMModel, experiment_resources["model"].id)
    model.default_temperature = 1.9
    model.model_identifier = "changed-after-snapshot"
    db_session.flush()

    job = ExperimentService(db_session).list_jobs(
        queued_experiment.id
    ).items[0]

    context = load_job_context(db_session, job.id)
    snapshot = db_session.get(ExperimentModel, job.experiment_model_id)

    assert context.temperature == snapshot.temperature == 0.3
    assert context.model_identifier == snapshot.model_identifier
    assert context.model_identifier != "changed-after-snapshot"
    assert context.input in {"What is TCP?", "What is DNS?"}


# Result storage

def test_complete_job_stores_result_idempotently(
    db_session,
    queue_service,
    queued_experiment,
):

    handle = queue_service.claim_jobs("worker-1")[0]
    job = db_session.get(EvaluationJob, handle.id)

    repository = EvaluationResultRepository(db_session)
    first = FakeAdapter("m").generate(type("R", (), {"prompt": "a"})())
    repository.upsert_for_job(job, first)
    db_session.flush()

    queue_service.complete_job(
        handle.id,
        handle.lease_token,
        result=first.model_copy(update={"text": "final"}),
    )

    rows = db_session.scalars(
        select(EvaluationResult).where(EvaluationResult.job_id == handle.id)
    ).all()

    assert len(rows) == 1
    db_session.refresh(rows[0])
    assert rows[0].response_text == "final"
    assert rows[0].attempt_number == 1


def test_stale_worker_cannot_write_result(
    db_session,
    queue_service,
    queued_experiment,
):

    handle = queue_service.claim_jobs("worker-1")[0]
    response = FakeAdapter("m").generate(type("R", (), {"prompt": "a"})())

    with pytest.raises(JobLeaseLostError):
        queue_service.complete_job(handle.id, uuid.uuid4(), result=response)

    assert EvaluationResultRepository(db_session).get_by_job(handle.id) is None


# Executor

def test_executor_runs_job_and_stores_result(
    test_engine,
    session_factory,
    submitted_experiment,
):

    factory = adapter_factory()
    executor = make_executor(session_factory, factory=factory)

    assert executor.run_once() == JobOutcome.SUCCEEDED

    with committed_session(test_engine) as db:
        result = db.scalars(
            select(EvaluationResult).where(
                EvaluationResult.experiment_id == submitted_experiment
            )
        ).one()

    assert result.response_text.startswith("echo: Question ")
    assert result.input_tokens == 1000
    assert result.output_tokens == 500
    assert result.latency_ms == 12.5
    # 1000 * $1/M + 500 * $2/M
    assert result.cost_usd == Decimal("0.0020000000")
    assert factory.calls[0][0] == "ollama"


def test_executor_returns_none_when_queue_empty(session_factory):

    assert make_executor(session_factory).run_once() is None


def test_executor_completes_whole_experiment(
    test_engine,
    session_factory,
    submitted_experiment,
):

    executor = make_executor(session_factory)

    outcomes = [executor.run_once() for _ in range(CASE_COUNT)]

    assert outcomes == [JobOutcome.SUCCEEDED] * CASE_COUNT
    assert executor.run_once() is None
    assert experiment_status(test_engine, submitted_experiment) == "completed"
    assert result_count(test_engine, submitted_experiment) == CASE_COUNT


def _raise(exc):

    def behaviour(_request):
        raise exc

    return behaviour


def test_retryable_provider_error_schedules_retry(
    test_engine,
    session_factory,
    submitted_experiment,
):

    executor = make_executor(
        session_factory,
        behaviour=_raise(LLMRateLimitError("raw provider text")),
    )

    assert executor.run_once() == JobOutcome.RETRY_SCHEDULED

    job = next(
        job for job in job_rows(test_engine, submitted_experiment)
        if job.last_error_code
    )

    assert job.status == JobStatus.QUEUED
    assert job.last_error_code == "LLMRateLimitError"
    # The raw provider message is never stored.
    assert "raw provider text" not in job.last_error
    assert result_count(test_engine, submitted_experiment) == 0


def test_non_retryable_provider_error_fails_job(
    test_engine,
    session_factory,
    submitted_experiment,
):

    executor = make_executor(
        session_factory,
        behaviour=_raise(LLMAuthenticationError("bad key")),
    )

    assert executor.run_once() == JobOutcome.FAILED


def test_missing_provider_configuration_fails_job(
    test_engine,
    session_factory,
    submitted_experiment,
):

    def factory(provider, model_identifier):
        raise LLMConfigurationError("API key is not configured")

    executor = make_executor(session_factory, factory=factory)

    assert executor.run_once() == JobOutcome.FAILED

    failed = [
        job for job in job_rows(test_engine, submitted_experiment)
        if job.status == JobStatus.FAILED
    ]

    assert failed[0].last_error_code == "LLMConfigurationError"


def test_unexpected_error_fails_job_with_worker_code(
    test_engine,
    session_factory,
    submitted_experiment,
):

    executor = make_executor(
        session_factory,
        behaviour=_raise(RuntimeError("boom")),
    )

    assert executor.run_once() == JobOutcome.FAILED

    failed = [
        job for job in job_rows(test_engine, submitted_experiment)
        if job.status == JobStatus.FAILED
    ]

    assert failed[0].last_error_code == "worker_error"


def test_lease_lost_mid_inference_discards_result(
    test_engine,
    session_factory,
    submitted_experiment,
):

    def cancel_during_inference(_request):
        with committed_session(test_engine) as db:
            ExperimentService(db).cancel_experiment(submitted_experiment)

    executor = make_executor(
        session_factory,
        behaviour=cancel_during_inference,
    )

    assert executor.run_once() == JobOutcome.LEASE_LOST
    assert result_count(test_engine, submitted_experiment) == 0
    assert experiment_status(test_engine, submitted_experiment) == "cancelled"


def test_heartbeat_renews_lease_during_inference(
    test_engine,
    session_factory,
    submitted_experiment,
):

    with committed_session(test_engine) as db:
        handle = JobQueueService(db).claim_jobs("worker-1")[0]

    with LeaseHeartbeat(session_factory, handle, 0.05) as heartbeat:
        time.sleep(0.4)

    assert heartbeat.beats >= 2
    assert not heartbeat.lease_lost.is_set()

    with committed_session(test_engine) as db:
        job = db.get(EvaluationJob, handle.id)

    assert job.heartbeat_at is not None
    assert job.lease_expires_at >= handle.lease_expires_at


def test_heartbeat_detects_revoked_lease(
    test_engine,
    session_factory,
    submitted_experiment,
):

    with committed_session(test_engine) as db:
        handle = JobQueueService(db).claim_jobs("worker-1")[0]

    with committed_session(test_engine) as db:
        ExperimentService(db).cancel_experiment(submitted_experiment)

    with LeaseHeartbeat(session_factory, handle, 0.05) as heartbeat:
        assert heartbeat.lease_lost.wait(2)


# Pool

def test_pool_processes_all_jobs_and_stops(
    test_engine,
    session_factory,
    submitted_experiment,
):

    def slow(_request):
        time.sleep(0.01)

    pool = WorkerPool(
        session_factory=session_factory,
        executor_factory=lambda index: make_executor(
            session_factory,
            behaviour=slow,
        ),
        concurrency=4,
        poll_interval_seconds=0.05,
        recovery_interval_seconds=0.2,
    )

    pool.start()

    try:
        assert wait_for(
            lambda: experiment_status(test_engine, submitted_experiment)
            == "completed"
        )
    finally:
        assert pool.stop(timeout=5)

    assert result_count(test_engine, submitted_experiment) == CASE_COUNT

    jobs = job_rows(test_engine, submitted_experiment)

    assert {job.status for job in jobs} == {JobStatus.SUCCEEDED}
    assert all(job.lease_token is None for job in jobs)


def test_pool_recovers_job_from_crashed_worker(
    test_engine,
    session_factory,
    submitted_experiment,
):

    # Simulate a worker that claimed a job and then died.
    with committed_session(test_engine) as db:
        orphan = JobQueueService(db).claim_jobs("crashed-worker")[0]

    with committed_session(test_engine) as db:
        db.execute(
            update(EvaluationJob)
            .where(EvaluationJob.id == orphan.id)
            .values(
                lease_expires_at=func.now()
                - func.make_interval(0, 0, 0, 0, 0, 1)
            )
        )
        db.commit()

    pool = WorkerPool(
        session_factory=session_factory,
        executor_factory=lambda index: make_executor(session_factory),
        concurrency=2,
        poll_interval_seconds=0.05,
        recovery_interval_seconds=0.1,
    )

    pool.start()

    try:
        assert wait_for(
            lambda: experiment_status(test_engine, submitted_experiment)
            == "completed"
        )
    finally:
        assert pool.stop(timeout=5)

    with committed_session(test_engine) as db:
        job = db.get(EvaluationJob, orphan.id)
        result = EvaluationResultRepository(db).get_by_job(orphan.id)

    assert job.status == JobStatus.SUCCEEDED
    assert job.attempt_count == 2
    assert result.attempt_number == 2


def test_pool_stop_without_jobs_is_clean(session_factory):

    pool = WorkerPool(
        session_factory=session_factory,
        executor_factory=lambda index: make_executor(session_factory),
        concurrency=2,
        poll_interval_seconds=0.05,
        recovery_interval_seconds=0.1,
    )

    pool.start()
    time.sleep(0.1)

    assert pool.stop(timeout=5)

    with pytest.raises(RuntimeError):
        pool.start()


def test_pool_rejects_zero_concurrency(session_factory):

    with pytest.raises(ValueError):
        WorkerPool(
            session_factory=session_factory,
            executor_factory=lambda index: make_executor(session_factory),
            concurrency=0,
        )


# Command line

def test_parse_args_defaults():

    args = parse_args([])

    assert 1 <= args.concurrency <= 64


@pytest.mark.parametrize("value", ["0", "65"])
def test_parse_args_rejects_bad_concurrency(value):

    with pytest.raises(SystemExit):
        parse_args(["--concurrency", value])


def test_executor_stores_scores_with_result(
    test_engine,
    session_factory,
    submitted_experiment,
):

    from app.models.evaluation_score import EvaluationScore

    executor = make_executor(session_factory)

    assert executor.run_once() == JobOutcome.SUCCEEDED

    with committed_session(test_engine) as db:
        scores = db.scalars(
            select(EvaluationScore).where(
                EvaluationScore.experiment_id == submitted_experiment
            )
        ).all()

    # The committed fixture selects only exact_match; the echo response
    # ("echo: Question N") does not match "Answer N".
    assert [(score.metric, score.score) for score in scores] == [
        ("exact_match", 0.0)
    ]
