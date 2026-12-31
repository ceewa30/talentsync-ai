"""Process-local, privacy-safe application metrics."""

from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter

from prometheus_client import CollectorRegistry, Counter, Histogram

REGISTRY = CollectorRegistry()

HTTP_REQUESTS = Counter(
    "talentsync_http_requests",
    "Completed HTTP requests",
    ["method", "route", "status"],
    registry=REGISTRY,
)
HTTP_DURATION = Histogram(
    "talentsync_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120),
    registry=REGISTRY,
)
AI_QUOTA = Counter(
    "talentsync_ai_quota_reservations",
    "AI quota reservation decisions",
    ["outcome"],
    registry=REGISTRY,
)
AI_OPERATIONS = Counter(
    "talentsync_ai_operations",
    "Logical AI operations by outcome",
    ["operation", "outcome"],
    registry=REGISTRY,
)
AI_DURATION = Histogram(
    "talentsync_ai_operation_duration_seconds",
    "Logical AI operation duration in seconds",
    ["operation", "outcome"],
    buckets=(0.1, 0.25, 0.5, 1, 2.5, 5, 10, 20, 30, 60, 120, 300),
    registry=REGISTRY,
)

QUOTA_OUTCOMES = frozenset({"granted", "denied", "unavailable"})
OPERATIONS = frozenset(
    {
        "resume_parse",
        "job_parse",
        "resume_embedding",
        "job_embedding",
        "job_search_embedding",
        "match_recommendations",
    }
)

# Initialize the fixed quota labels so zero counts are visible before traffic.
for outcome in QUOTA_OUTCOMES:
    AI_QUOTA.labels(outcome=outcome)


def record_quota_outcome(outcome: str) -> None:
    """Only accept bounded, application-defined labels."""
    if outcome not in QUOTA_OUTCOMES:
        raise ValueError("Unknown AI quota outcome.")
    AI_QUOTA.labels(outcome=outcome).inc()


@contextmanager
def measure_ai_operation(operation: str) -> Iterator[None]:
    """Measure a single logical provider operation, never its payload."""
    name = operation if operation in OPERATIONS else "other"
    start = perf_counter()
    outcome = "error"
    try:
        yield
        outcome = "success"
    finally:
        AI_OPERATIONS.labels(operation=name, outcome=outcome).inc()
        AI_DURATION.labels(operation=name, outcome=outcome).observe(
            perf_counter() - start
        )


for operation in sorted(OPERATIONS | {"other"}):
    for outcome in ("success", "error"):
        AI_OPERATIONS.labels(
            operation=operation,
            outcome=outcome,
        )

        AI_DURATION.labels(
            operation=operation,
            outcome=outcome,
        )
