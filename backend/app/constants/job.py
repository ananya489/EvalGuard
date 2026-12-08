from enum import StrEnum


class JobStatus(StrEnum):

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE_JOB_STATUSES = frozenset({
    JobStatus.QUEUED,
    JobStatus.RUNNING,
})


TERMINAL_JOB_STATUSES = frozenset({
    JobStatus.SUCCEEDED,
    JobStatus.FAILED,
    JobStatus.CANCELLED,
})


# Error code recorded when a lease expires and recovery takes over.
LEASE_EXPIRED_ERROR_CODE = "lease_expired"

# Stored error messages are truncated to this many characters.
MAX_JOB_ERROR_LENGTH = 1000

MAX_WORKER_ID_LENGTH = 100
MAX_ERROR_CODE_LENGTH = 50

MIN_JOB_PRIORITY = -1000
MAX_JOB_PRIORITY = 1000
