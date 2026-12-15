from datetime import datetime
from uuid import UUID

from sqlalchemy import Date, Select, Text, cast, func, or_, select, true, update
from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.orm import Session

from app.db.models import Inspection, InspectionBatch, InspectionFeedback, ModelVersion
from app.schemas.dashboard import DashboardFilters
from app.schemas.inspection import InspectionFilters, InspectionScope


def persist_inspection(engine: Engine, inspection: Inspection) -> datetime:
    with Session(engine) as session, session.begin():
        session.add(inspection)
        session.flush()
        created_at = inspection.created_at
    return created_at


def create_batch(engine: Engine, total_images: int) -> UUID:
    with Session(engine) as session, session.begin():
        batch = InspectionBatch(
            total_images=total_images,
            success_count=0,
            failure_count=0,
            status="processing",
            errors=[],
        )
        session.add(batch)
        session.flush()
        batch_id = batch.id
    return batch_id


def finish_batch(
    engine: Engine,
    batch_id: UUID,
    *,
    status: str,
    success_count: int,
    errors: list[dict],
) -> None:
    with engine.begin() as connection:
        connection.execute(
            update(InspectionBatch)
            .where(InspectionBatch.id == batch_id, InspectionBatch.status == "processing")
            .values(
                status=status,
                success_count=success_count,
                failure_count=len(errors),
                errors=errors,
                completed_at=func.now(),
            )
            .returning(InspectionBatch.id)
        ).scalar_one()


def _inspection_summaries() -> Select:
    return select(
        Inspection.id.label("inspection_id"),
        Inspection.batch_id,
        Inspection.filename,
        Inspection.predicted_class,
        ModelVersion.config["class_mapping"][cast(Inspection.predicted_class, Text)].astext.label("label"),
        Inspection.defect_score.label("defect_probability"),
        Inspection.threshold,
        Inspection.inference_time_ms,
        ModelVersion.version.label("model_version"),
        Inspection.created_at,
    ).select_from(Inspection).join(ModelVersion, Inspection.model_id == ModelVersion.id)


def apply_inspection_scope(query: Select, filters: InspectionScope) -> Select:
    if filters.model_version is not None:
        query = query.where(ModelVersion.version == filters.model_version)
    if filters.start is not None:
        query = query.where(Inspection.created_at >= filters.start)
    if filters.end is not None:
        query = query.where(Inspection.created_at < filters.end)
    return query


def inspection_day_utc():
    return cast(func.timezone("UTC", Inspection.created_at), Date)


def find_inspections(engine: Engine, filters: InspectionFilters) -> tuple[list[RowMapping], int]:
    query = apply_inspection_scope(_inspection_summaries(), filters)
    if filters.q is not None:
        filename_matches = Inspection.filename.icontains(filters.q, autoescape=True)
        try:
            inspection_id = UUID(filters.q)
        except ValueError:
            query = query.where(filename_matches)
        else:
            query = query.where(or_(filename_matches, Inspection.id == inspection_id))
    if filters.predicted_class is not None:
        query = query.where(Inspection.predicted_class == filters.predicted_class)
    offset = (filters.page - 1) * filters.page_size
    if filters.sort == "oldest":
        ordering = (Inspection.created_at.asc(), Inspection.id.asc())
    else:
        ordering = (Inspection.created_at.desc(), Inspection.id.desc())

    count = query.with_only_columns(func.count(), maintain_column_froms=True)
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
        total = connection.execute(count).scalar_one()
        if offset >= total:
            return [], total
        page = query.order_by(*ordering).offset(offset).limit(filters.page_size)
        return list(connection.execute(page).mappings()), total


def summarize_inspections(
    engine: Engine, filters: DashboardFilters,
) -> tuple[RowMapping, list[RowMapping], list[RowMapping]]:
    filtered = apply_inspection_scope(_inspection_summaries(), filters)
    counts_query = filtered.with_only_columns(
        func.count().label("total_inspections"),
        func.count().filter(Inspection.predicted_class == 1).label("defective_count"),
        maintain_column_froms=True,
    )
    utc_day = inspection_day_utc()
    trend_query = (
        filtered.with_only_columns(
            utc_day.label("date_utc"),
            func.count().label("inspection_count"),
            maintain_column_froms=True,
        )
        .group_by(utc_day)
        .order_by(utc_day)
    )
    recent_query = filtered.order_by(
        Inspection.created_at.desc(), Inspection.id.desc(),
    ).limit(filters.recent_limit)

    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
        counts = connection.execute(counts_query).mappings().one()
        if counts["total_inspections"] == 0:
            return counts, [], []
        trend = list(connection.execute(trend_query).mappings())
        recent = list(connection.execute(recent_query).mappings())
        return counts, trend, recent


def latest_inspection_review():
    return (
        select(
            InspectionFeedback.id.label("review_id"),
            InspectionFeedback.status.label("review_status"),
            InspectionFeedback.actual_class.label("review_class"),
            InspectionFeedback.notes.label("review_notes"),
            InspectionFeedback.created_at.label("review_created_at"),
        )
        .where(InspectionFeedback.inspection_id == Inspection.id)
        .order_by(InspectionFeedback.created_at.desc(), InspectionFeedback.id.desc())
        .limit(1)
        .lateral()
    )


def find_inspection(engine: Engine, inspection_id: UUID) -> RowMapping | None:
    latest_review = latest_inspection_review()
    query = (
        _inspection_summaries()
        .add_columns(
            Inspection.width, Inspection.height, Inspection.size_bytes, Inspection.media_type,
            Inspection.storage_key, Inspection.heatmap_key, Inspection.explanation_version,
            *latest_review.c,
        )
        .outerjoin(latest_review, true())
        .where(Inspection.id == inspection_id)
    )
    with engine.connect() as connection:
        return connection.execute(query).mappings().one_or_none()


def find_original_image(engine: Engine, inspection_id: UUID) -> RowMapping | None:
    query = select(Inspection.storage_key, Inspection.media_type).where(Inspection.id == inspection_id)
    with engine.connect() as connection:
        return connection.execute(query).mappings().one_or_none()
