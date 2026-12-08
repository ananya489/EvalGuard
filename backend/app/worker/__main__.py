"""Entry point: ``python -m app.worker [--concurrency N] [--worker-id ID]``."""

import argparse
import os
import signal
import socket
import threading

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.db.session import SessionLocal, engine
from app.worker.executor import JobExecutor, new_worker_id
from app.worker.pool import WorkerPool


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        prog="python -m app.worker",
        description="Run the EvalGuard background worker pool.",
    )

    parser.add_argument(
        "--concurrency",
        type=int,
        default=settings.WORKER_CONCURRENCY,
        help="Number of worker threads (default from WORKER_CONCURRENCY).",
    )

    parser.add_argument(
        "--worker-id",
        default=settings.WORKER_ID,
        help="Worker id prefix (default: hostname-pid).",
    )

    args = parser.parse_args(argv)

    if not 1 <= args.concurrency <= 64:
        parser.error("--concurrency must be between 1 and 64")

    return args


def main(argv: list[str] | None = None) -> None:

    setup_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)
    logger = get_logger("app.worker")

    args = parse_args(argv)

    prefix = args.worker_id or f"{socket.gethostname()}-{os.getpid()}"
    prefix = prefix[:80]

    pool = WorkerPool(
        session_factory=SessionLocal,
        executor_factory=lambda index: JobExecutor(
            session_factory=SessionLocal,
            worker_id=new_worker_id(f"{prefix}-{index}"),
        ),
        concurrency=args.concurrency,
    )

    shutdown = threading.Event()

    def request_shutdown(signum, _frame):
        logger.info("Received signal %s; shutting down", signum)
        shutdown.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, request_shutdown)

    pool.start()

    try:
        while not shutdown.wait(1):
            pass
    finally:
        pool.stop()
        engine.dispose()


if __name__ == "__main__":
    main()
