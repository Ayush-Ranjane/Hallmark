from datetime import datetime
from uuid import UUID

from sqlalchemy import Text, cast, func, or_, select, update
from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.orm import Session

from app.db.models import Inspection, InspectionBatch, ModelVersion
from app.schemas.inspection import InspectionFilters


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


def find_inspections(engine: Engine, filters: InspectionFilters) -> tuple[list[RowMapping], int]:
    query = select(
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
    if filters.model_version is not None:
        query = query.where(ModelVersion.version == filters.model_version)
    if filters.start is not None:
        query = query.where(Inspection.created_at >= filters.start)
    if filters.end is not None:
        query = query.where(Inspection.created_at < filters.end)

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
