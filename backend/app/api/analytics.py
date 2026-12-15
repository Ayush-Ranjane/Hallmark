from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.core.errors import get_request_id
from app.schemas.analytics import InspectionDistribution, InspectionLatency, InspectionTrends
from app.schemas.errors import ErrorResponse
from app.schemas.inspection import InspectionScope
from app.services import analytics


router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)


@router.get("/trends")
def get_trends(request: Request, scope: Annotated[InspectionScope, Query()]) -> InspectionTrends:
    """Return daily UTC inspection counts and observed defect rates."""
    return analytics.trends(request.app.state.database_engine, scope, request_id=get_request_id(request))


@router.get("/distribution")
def get_distribution(request: Request, scope: Annotated[InspectionScope, Query()]) -> InspectionDistribution:
    """Return class counts, defect-score buckets, and verified feedback coverage."""
    return analytics.distribution(request.app.state.database_engine, scope, request_id=get_request_id(request))


@router.get("/latency")
def get_latency(request: Request, scope: Annotated[InspectionScope, Query()]) -> InspectionLatency:
    """Return overall and daily statistics for recorded inference latency."""
    return analytics.latency(request.app.state.database_engine, scope, request_id=get_request_id(request))
