from enum import StrEnum


class ExperimentStatus(StrEnum):

    DRAFT = "draft"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EvaluationMetric(StrEnum):

    EXACT_MATCH = "exact_match"
    TOKEN_F1 = "token_f1"
    SEMANTIC_SIMILARITY = "semantic_similarity"
    LLM_JUDGE = "llm_judge"


TERMINAL_EXPERIMENT_STATUSES = frozenset({
    ExperimentStatus.COMPLETED,
    ExperimentStatus.FAILED,
    ExperimentStatus.CANCELLED,
})


EXPERIMENT_STATE_TRANSITIONS = {
    ExperimentStatus.DRAFT: frozenset({
        ExperimentStatus.QUEUED,
        ExperimentStatus.CANCELLED,
    }),

    ExperimentStatus.QUEUED: frozenset({
        ExperimentStatus.RUNNING,
        ExperimentStatus.FAILED,
        ExperimentStatus.CANCELLED,
    }),

    ExperimentStatus.RUNNING: frozenset({
        ExperimentStatus.COMPLETED,
        ExperimentStatus.FAILED,
        ExperimentStatus.CANCELLED,
    }),

    ExperimentStatus.COMPLETED: frozenset(),

    ExperimentStatus.FAILED: frozenset(),

    ExperimentStatus.CANCELLED: frozenset(),
}


def can_transition(
    current_status: ExperimentStatus,
    target_status: ExperimentStatus,
) -> bool:

    return target_status in EXPERIMENT_STATE_TRANSITIONS[
        current_status
    ]


def is_terminal_status(
    status: ExperimentStatus,
) -> bool:

    return status in TERMINAL_EXPERIMENT_STATUSES