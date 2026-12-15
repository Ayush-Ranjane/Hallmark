import logging
from typing import BinaryIO
from uuid import UUID

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ApiError
from app.repositories.inspections import find_inspection, find_inspections, find_original_image
from app.schemas.feedback import InspectionReview
from app.schemas.inspection import InspectionDetail, InspectionFilters, InspectionPage, InspectionSummary
from app.storage.base import StorageBackend


logger = logging.getLogger(__name__)


def list_inspections(
    engine: Engine | None, filters: InspectionFilters, *, request_id: str,
) -> InspectionPage:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection history is unavailable.")

    try:
        rows, total = find_inspections(engine, filters)
    except SQLAlchemyError:
        logger.exception("Could not read inspection history request_id=%s", request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection history is unavailable.") from None

    return InspectionPage(
        items=[InspectionSummary.model_validate(row) for row in rows],
        page=filters.page,
        page_size=filters.page_size,
        total=total,
    )


def inspection_detail(
    engine: Engine | None, storage: StorageBackend | None, inspection_id: UUID, *, request_id: str,
) -> InspectionDetail:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection details are unavailable.")
    try:
        row = find_inspection(engine, inspection_id)
    except SQLAlchemyError:
        logger.exception("Could not read inspection %s request_id=%s", inspection_id, request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection details are unavailable.") from None
    if row is None:
        raise ApiError(404, "INSPECTION_NOT_FOUND", "The inspection was not found.")

    review = None
    if row["review_id"] is not None:
        review = InspectionReview(
            review_id=row["review_id"],
            status=row["review_status"],
            actual_class=row["review_class"],
            notes=row["review_notes"],
            created_at=row["review_created_at"],
        )
    return InspectionDetail.model_validate({
        **row,
        "image_available": _object_available(storage, row["storage_key"], request_id),
        "current_review": review,
        "explanation_available": _object_available(storage, row["heatmap_key"], request_id),
    })


def _object_available(storage: StorageBackend | None, key: str | None, request_id: str) -> bool:
    if storage is None or key is None:
        return False
    try:
        return storage.exists(key)
    except (OSError, ValueError):
        logger.exception("Could not check stored inspection object request_id=%s", request_id)
        return False


def open_original_image(
    engine: Engine | None, storage: StorageBackend | None, inspection_id: UUID, *, request_id: str,
) -> tuple[BinaryIO, str]:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "The original image is unavailable.")
    try:
        row = find_original_image(engine, inspection_id)
    except SQLAlchemyError:
        logger.exception("Could not read image metadata for %s request_id=%s", inspection_id, request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "The original image is unavailable.") from None
    if row is None:
        raise ApiError(404, "INSPECTION_NOT_FOUND", "The inspection was not found.")
    if storage is None:
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The original image is unavailable.")

    media_type = row["media_type"]
    if media_type not in {"image/jpeg", "image/png"}:
        logger.error("Invalid stored image media type for %s request_id=%s", inspection_id, request_id)
        raise ApiError(503, "IMAGE_UNAVAILABLE", "The original image is unavailable.")
    try:
        return storage.read(row["storage_key"]), media_type
    except FileNotFoundError:
        raise ApiError(404, "IMAGE_NOT_FOUND", "The retained image was not found.") from None
    except (OSError, ValueError):
        logger.exception("Could not open original image for %s request_id=%s", inspection_id, request_id)
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The original image is unavailable.") from None
