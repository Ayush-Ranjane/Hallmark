import logging

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ApiError
from app.repositories.inspections import find_inspections
from app.schemas.inspection import InspectionFilters, InspectionPage, InspectionSummary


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
