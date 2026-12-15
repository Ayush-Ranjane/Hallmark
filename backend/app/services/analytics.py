import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ApiError
from app.repositories import analytics
from app.schemas.analytics import (
    ClassCounts,
    InferenceLatencyPoint,
    InspectionDistribution,
    InspectionLatency,
    InspectionTrendPoint,
    InspectionTrends,
    ScoreBucket,
)
from app.schemas.inspection import InspectionScope


logger = logging.getLogger(__name__)


@contextmanager
def _analytics_engine(engine: Engine | None, request_id: str) -> Iterator[Engine]:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection analytics are unavailable.")
    try:
        yield engine
    except SQLAlchemyError:
        logger.exception("Could not read inspection analytics request_id=%s", request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection analytics are unavailable.") from None


def _class_counts(sample_count: int, defective_count: int) -> ClassCounts:
    return ClassCounts(
        sample_count=sample_count,
        defective_count=defective_count,
        non_defective_count=sample_count - defective_count,
        observed_defect_rate=defective_count / sample_count if sample_count else None,
    )


def trends(engine: Engine | None, scope: InspectionScope, *, request_id: str) -> InspectionTrends:
    with _analytics_engine(engine, request_id) as database:
        rows = analytics.inspection_trends(database, scope)
    return InspectionTrends(
        sample_count=sum(row["sample_count"] for row in rows),
        daily=[
            InspectionTrendPoint(
                date_utc=row["date_utc"],
                **_class_counts(row["sample_count"], row["defective_count"]).model_dump(),
            )
            for row in rows
        ],
    )


def distribution(engine: Engine | None, scope: InspectionScope, *, request_id: str) -> InspectionDistribution:
    with _analytics_engine(engine, request_id) as database:
        rows = analytics.inspection_score_distribution(database, scope)
    total = sum(row["sample_count"] for row in rows)
    defective = sum(row["defective_count"] for row in rows)
    verified = sum(row["verified_count"] for row in rows)
    counts_by_bucket = {row["bucket"]: row["sample_count"] for row in rows}
    bounds = analytics.SCORE_BUCKET_BOUNDS
    buckets = [
        ScoreBucket(
            lower_bound=lower,
            upper_bound=upper,
            upper_inclusive=upper == 1.0,
            sample_count=counts_by_bucket.get(index, 0),
        )
        for index, (lower, upper) in enumerate(zip(bounds[:-1], bounds[1:], strict=True), start=1)
    ] if total else []
    return InspectionDistribution(
        **_class_counts(total, defective).model_dump(),
        score_buckets=buckets,
        verified_count=verified,
        verified_coverage=verified / total if total else None,
    )


def latency(engine: Engine | None, scope: InspectionScope, *, request_id: str) -> InspectionLatency:
    with _analytics_engine(engine, request_id) as database:
        stats, days = analytics.inspection_latency(database, scope)
    return InspectionLatency(
        **stats,
        daily=[InferenceLatencyPoint.model_validate(row) for row in days],
    )
