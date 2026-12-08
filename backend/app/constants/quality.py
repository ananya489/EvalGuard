from enum import StrEnum


class GateMetric(StrEnum):
    """Quality gate rule kinds (units match the dashboard).

    correctness_min / pass_rate_min / error_rate_max: ratio 0..1
    correctness_drop_max: percentage points versus the project baseline
    latency_max_ms: p95 latency in milliseconds
    cost_max_usd: total experiment cost in USD
    """

    CORRECTNESS_MIN = "correctness_min"
    PASS_RATE_MIN = "pass_rate_min"
    CORRECTNESS_DROP_MAX = "correctness_drop_max"
    LATENCY_MAX_MS = "latency_max_ms"
    ERROR_RATE_MAX = "error_rate_max"
    COST_MAX_USD = "cost_max_usd"


# A case passes when its correctness score reaches this value.
PASS_THRESHOLD = 0.5

# Severity of a metric drop, in percentage points.
MINOR_DROP_POINTS = 1.0
MAJOR_DROP_POINTS = 3.0
CRITICAL_DROP_POINTS = 5.0
