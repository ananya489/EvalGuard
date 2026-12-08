"""Execute a single claimed job: inference outside any transaction.

Each database step uses its own short-lived session from the injected
session factory, so no transaction or row lock is held while the model
provider is being called.
"""

import logging
import threading
import uuid

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from sqlalchemy.orm import Session

from app.core.config import Settings, settings as default_settings
from app.constants.job import JobStatus
from app.core.exceptions import JobLeaseLostError
from app.llm.accounting import apply_cost_accounting
from app.llm.base import BaseLLMAdapter
from app.llm.exceptions import LLMError
from app.evaluation.scorer import EvaluationScorer
from app.llm.factory import LLMAdapterFactory
from app.schemas.evaluation_job import ClaimedJob
from app.services.job_queue_service import JobQueueService
from app.worker.context import JobContext, load_job_context


logger = logging.getLogger(__name__)


SessionFactory = Callable[[], Session]
AdapterFactory = Callable[[str, str], BaseLLMAdapter]

WORKER_ERROR_CODE = "worker_error"


class JobOutcome(StrEnum):

    SUCCEEDED = "succeeded"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"
    LEASE_LOST = "lease_lost"


def default_adapter_factory(
    provider: str,
    model_identifier: str,
) -> BaseLLMAdapter:

    return LLMAdapterFactory.create(
        provider=provider,
        model_identifier=model_identifier,
    )


class LeaseHeartbeat:
    """Background thread that renews a job lease while inference runs."""

    def __init__(
        self,
        session_factory: SessionFactory,
        job: ClaimedJob,
        interval_seconds: float,
    ) -> None:

        self._session_factory = session_factory
        self._job = job
        self._interval = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name=f"heartbeat-{job.id}",
            daemon=True,
        )
        self.lease_lost = threading.Event()
        self.beats = 0

    def __enter__(self) -> "LeaseHeartbeat":
        self._thread.start()
        return self

    def __exit__(self, *exc_info) -> None:
        self._stop.set()
        self._thread.join()

    def _run(self) -> None:

        while not self._stop.wait(self._interval):

            try:
                with self._session_factory() as db:
                    JobQueueService(db).heartbeat(
                        self._job.id,
                        self._job.lease_token,
                    )
                self.beats += 1

            except JobLeaseLostError:
                logger.warning("Lease lost for job %s", self._job.id)
                self.lease_lost.set()
                return

            except Exception:
                # Transient database trouble: keep trying until the lease
                # expires; recovery handles the job if heartbeats never land.
                logger.exception(
                    "Heartbeat failed for job %s",
                    self._job.id,
                )


@dataclass
class JobExecutor:

    session_factory: SessionFactory
    worker_id: str
    adapter_factory: AdapterFactory = default_adapter_factory
    settings: Settings = field(default_factory=lambda: default_settings)
    heartbeat_interval_seconds: float | None = None
    scorer: EvaluationScorer = field(default_factory=EvaluationScorer)

    def _queue(self, db: Session) -> JobQueueService:
        return JobQueueService(db, settings=self.settings)

    def run_once(self) -> JobOutcome | None:
        """Claim and execute one job. Returns None if nothing was available."""

        with self.session_factory() as db:
            claimed = self._queue(db).claim_jobs(self.worker_id, limit=1)

        if not claimed:
            return None

        return self.execute(claimed[0])

    def execute(self, job: ClaimedJob) -> JobOutcome:

        interval = (
            self.heartbeat_interval_seconds
            or self.settings.JOB_LEASE_SECONDS / 3
        )

        try:

            with self.session_factory() as db:
                context = load_job_context(db, job.id)

            with LeaseHeartbeat(
                self.session_factory,
                job,
                interval,
            ) as heartbeat:
                response = self._infer(context)
                # Scoring may call embedding or judge models, so it also
                # runs outside any transaction while the lease is renewed.
                scores = self.scorer.score(
                    context.to_scoring_input(response.text)
                )

            if heartbeat.lease_lost.is_set():
                return self._discard(job)

            with self.session_factory() as db:
                self._queue(db).complete_job(
                    job.id,
                    job.lease_token,
                    result=response,
                    scores=scores,
                )

            return JobOutcome.SUCCEEDED

        except JobLeaseLostError:
            return self._discard(job)

        except LLMError as exc:
            return self._report_failure(
                job,
                error_code=type(exc).__name__,
                error_message=(
                    "Model provider request failed "
                    f"({type(exc).__name__})"
                ),
                retryable=exc.retryable,
            )

        except Exception as exc:
            logger.exception("Unexpected error executing job %s", job.id)
            return self._report_failure(
                job,
                error_code=WORKER_ERROR_CODE,
                error_message=f"Worker error ({type(exc).__name__})",
                retryable=False,
            )

    def _infer(self, context: JobContext):

        adapter = self.adapter_factory(
            context.provider,
            context.model_identifier,
        )

        response = adapter.generate(context.to_request())

        return apply_cost_accounting(
            response=response,
            input_cost_per_million=context.input_cost_per_million,
            output_cost_per_million=context.output_cost_per_million,
        )

    def _report_failure(
        self,
        job: ClaimedJob,
        error_code: str,
        error_message: str,
        retryable: bool,
    ) -> JobOutcome:

        try:
            with self.session_factory() as db:
                status = self._queue(db).fail_job(
                    job.id,
                    job.lease_token,
                    error_code=error_code,
                    error_message=error_message,
                    retryable=retryable,
                )
        except JobLeaseLostError:
            return self._discard(job)

        if status == JobStatus.QUEUED:
            return JobOutcome.RETRY_SCHEDULED

        return JobOutcome.FAILED

    @staticmethod
    def _discard(job: ClaimedJob) -> JobOutcome:

        logger.warning(
            "Discarding output for job %s: lease no longer held",
            job.id,
        )

        return JobOutcome.LEASE_LOST


def new_worker_id(prefix: str) -> str:
    """Unique id per worker thread, within the 100-character limit."""

    return f"{prefix}-{uuid.uuid4().hex[:8]}"[:100]
