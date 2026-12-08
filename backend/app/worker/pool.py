"""Thread pool that keeps claiming jobs, plus a lease-recovery loop."""

import logging
import threading

from collections.abc import Callable

from app.core.config import Settings, settings as default_settings
from app.services.job_queue_service import JobQueueService
from app.worker.executor import JobExecutor, SessionFactory


logger = logging.getLogger(__name__)


class WorkerPool:

    def __init__(
        self,
        session_factory: SessionFactory,
        executor_factory: Callable[[int], JobExecutor],
        concurrency: int,
        settings: Settings = default_settings,
        poll_interval_seconds: float | None = None,
        recovery_interval_seconds: float | None = None,
    ) -> None:

        if concurrency < 1:
            raise ValueError("Concurrency must be at least 1")

        self._session_factory = session_factory
        self._executor_factory = executor_factory
        self._concurrency = concurrency
        self._settings = settings
        self._poll_interval = (
            poll_interval_seconds
            or settings.WORKER_POLL_INTERVAL_SECONDS
        )
        self._recovery_interval = (
            recovery_interval_seconds
            or settings.JOB_LEASE_SECONDS
        )
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def start(self) -> None:

        if self._threads:
            raise RuntimeError("Worker pool already started")

        for index in range(self._concurrency):
            self._threads.append(
                threading.Thread(
                    target=self._work_loop,
                    args=(self._executor_factory(index),),
                    name=f"worker-{index}",
                    daemon=True,
                )
            )

        self._threads.append(
            threading.Thread(
                target=self._recovery_loop,
                name="lease-recovery",
                daemon=True,
            )
        )

        for thread in self._threads:
            thread.start()

        logger.info(
            "Worker pool started with %d worker threads",
            self._concurrency,
        )

    def stop(self, timeout: float | None = None) -> bool:
        """Stop claiming new jobs and wait for in-flight jobs to finish.

        Returns True if every thread exited within ``timeout``. Jobs still
        running after that are recovered once their leases expire.
        """

        self._stop.set()

        timeout = (
            timeout
            if timeout is not None
            else self._settings.WORKER_SHUTDOWN_TIMEOUT_SECONDS
        )

        for thread in self._threads:
            thread.join(timeout)

        finished = not any(thread.is_alive() for thread in self._threads)

        logger.info("Worker pool stopped (clean=%s)", finished)

        return finished

    def _work_loop(self, executor: JobExecutor) -> None:

        while not self._stop.is_set():

            try:
                outcome = executor.run_once()
            except Exception:
                logger.exception("Worker loop error")
                outcome = None

            if outcome is None:
                self._stop.wait(self._poll_interval)

    def _recovery_loop(self) -> None:

        while not self._stop.is_set():

            try:
                with self._session_factory() as db:
                    result = JobQueueService(
                        db,
                        settings=self._settings,
                    ).recover_expired_leases()

                if result.requeued or result.failed:
                    logger.info(
                        "Recovered expired leases: %d requeued, %d failed",
                        result.requeued,
                        result.failed,
                    )

            except Exception:
                logger.exception("Lease recovery error")

            self._stop.wait(self._recovery_interval)
