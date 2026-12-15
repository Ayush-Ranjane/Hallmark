from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.core.errors import get_request_id
from app.schemas.dashboard import DashboardFilters, DashboardSummary
from app.schemas.errors import ErrorResponse
from app.services.dashboard import dashboard_summary


router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def get_dashboard_summary(
    request: Request, filters: Annotated[DashboardFilters, Query()],
) -> DashboardSummary:
    """Return stored inspection counts, UTC daily volume, and recent inspections."""
    return dashboard_summary(
        request.app.state.database_engine, filters, request_id=get_request_id(request),
    )
