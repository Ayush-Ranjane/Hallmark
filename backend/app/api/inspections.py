from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.core.errors import get_request_id
from app.schemas.errors import ErrorResponse
from app.schemas.inspection import InspectionFilters, InspectionPage
from app.services.history import list_inspections


router = APIRouter(prefix="/inspections", tags=["Inspections"])


@router.get(
    "",
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
def inspection_history(
    request: Request, filters: Annotated[InspectionFilters, Query()],
) -> InspectionPage:
    """List saved inspections with search, filtering, sorting, and pagination."""
    return list_inspections(
        request.app.state.database_engine, filters, request_id=get_request_id(request),
    )
