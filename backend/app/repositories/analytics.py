from sqlalchemy import Double, func, select, true
from sqlalchemy.dialects.postgresql import array
from sqlalchemy.engine import Engine, RowMapping

from app.db.models import Inspection, ModelVersion
from app.repositories.inspections import apply_inspection_scope, inspection_day_utc, latest_inspection_review
from app.schemas.inspection import InspectionScope


SCORE_BUCKET_BOUNDS = tuple(index / 10 for index in range(11))


def _scoped_rows(scope: InspectionScope, *columns):
    query = select(*columns).select_from(Inspection)
    if scope.model_version is not None:
        query = query.join(ModelVersion, ModelVersion.id == Inspection.model_id)
    return apply_inspection_scope(query, scope)


def inspection_trends(engine: Engine, scope: InspectionScope) -> list[RowMapping]:
    day = inspection_day_utc()
    query = _scoped_rows(
        scope,
        day.label("date_utc"),
        func.count().label("sample_count"),
        func.count().filter(Inspection.predicted_class == 1).label("defective_count"),
    ).group_by(day).order_by(day)
    with engine.connect() as connection:
        return list(connection.execute(query).mappings())


def inspection_score_distribution(engine: Engine, scope: InspectionScope) -> list[RowMapping]:
    # PostgreSQL's array form uses inclusive lower bounds. Leaving 1.0 out of
    # the array includes it in the last bucket alongside scores >= 0.9.
    bucket = func.width_bucket(Inspection.defect_score, array(SCORE_BUCKET_BOUNDS[:-1], type_=Double))
    review = latest_inspection_review()
    query = (
        _scoped_rows(
            scope,
            bucket.label("bucket"),
            func.count().label("sample_count"),
            func.count().filter(Inspection.predicted_class == 1).label("defective_count"),
            func.count().filter(
                review.c.review_status.in_(("confirmed_defective", "confirmed_non_defective")),
            ).label("verified_count"),
        )
        .outerjoin(review, true())
        .group_by(bucket)
    )
    with engine.connect() as connection:
        return list(connection.execute(query).mappings())


def inspection_latency(engine: Engine, scope: InspectionScope) -> tuple[RowMapping, list[RowMapping]]:
    latency = Inspection.inference_time_ms
    aggregates = (
        func.count().label("sample_count"),
        func.avg(latency).label("mean_inference_ms"),
        func.percentile_cont(0.50).within_group(latency).label("p50_inference_ms"),
        func.percentile_cont(0.95).within_group(latency).label("p95_inference_ms"),
    )
    day = inspection_day_utc()
    total_query = _scoped_rows(scope, *aggregates)
    daily_query = _scoped_rows(scope, day.label("date_utc"), *aggregates).group_by(day).order_by(day)
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
        total = connection.execute(total_query).mappings().one()
        days = list(connection.execute(daily_query).mappings()) if total["sample_count"] else []
        return total, days
