import logging

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ApiError
from app.repositories.inspections import summarize_inspections
from app.schemas.dashboard import DashboardFilters, DashboardSummary, InspectionVolumePoint
from app.schemas.inspection import InspectionSummary


logger = logging.getLogger(__name__)


def dashboard_summary(
    engine: Engine | None, filters: DashboardFilters, *, request_id: str,
) -> DashboardSummary:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "The dashboard summary is unavailable.")
    try:
        counts, trend, recent = summarize_inspections(engine, filters)
    except SQLAlchemyError:
        logger.exception("Could not read dashboard summary request_id=%s", request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "The dashboard summary is unavailable.") from None

    total = counts["total_inspections"]
    defective = counts["defective_count"]
    return DashboardSummary(
        total_inspections=total,
        defective_count=defective,
        non_defective_count=total - defective,
        observed_defect_rate=defective / total if total else None,
        volume_trend=[InspectionVolumePoint.model_validate(row) for row in trend],
        recent_inspections=[InspectionSummary.model_validate(row) for row in recent],
    )
