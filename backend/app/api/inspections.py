from collections.abc import Iterator
from functools import partial
from typing import Annotated, BinaryIO
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.core.errors import ApiError, get_request_id
from app.schemas.errors import ErrorResponse
from app.schemas.explanation import ExplanationResponse
from app.schemas.feedback import FeedbackRequest, FeedbackResponse
from app.schemas.inspection import InspectionDetail, InspectionFilters, InspectionPage
from app.services.explanations import open_heatmap
from app.services.feedback import create_feedback
from app.services.history import inspection_detail, list_inspections, open_original_image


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


INSPECTION_ERRORS = {code: {"model": ErrorResponse} for code in (404, 422, 503)}


@router.get("/{id}", responses=INSPECTION_ERRORS)
def get_inspection(request: Request, id: UUID) -> InspectionDetail:
    """Return saved metadata, the latest review, and file availability."""
    state = request.app.state
    return inspection_detail(state.database_engine, state.storage, id, request_id=get_request_id(request))


def _original_image(request: Request, id: UUID) -> Iterator[tuple[BinaryIO, str]]:
    state = request.app.state
    stream, media_type = open_original_image(
        state.database_engine, state.storage, id, request_id=get_request_id(request),
    )
    with stream:
        yield stream, media_type


@router.get(
    "/{id}/image",
    response_class=StreamingResponse,
    responses={
        200: {"content": {
            media: {"schema": {"type": "string", "format": "binary"}}
            for media in ("image/jpeg", "image/png")
        }},
        **INSPECTION_ERRORS,
    },
)
def get_inspection_image(image: Annotated[tuple[BinaryIO, str], Depends(_original_image)]) -> StreamingResponse:
    """Stream the retained original image for a saved inspection."""
    return _stream_image(*image)


def _stream_image(stream: BinaryIO, media_type: str) -> StreamingResponse:
    return StreamingResponse(
        iter(partial(stream.read, 64 * 1024), b""),
        media_type=media_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{id}/feedback", status_code=201, responses={400: {"model": ErrorResponse}, **INSPECTION_ERRORS})
def post_inspection_feedback(request: Request, id: UUID, review: FeedbackRequest) -> FeedbackResponse:
    """Append a human review to an inspection."""
    return create_feedback(
        request.app.state.database_engine, id, review, request_id=get_request_id(request),
    )


@router.post("/{id}/explain", responses={429: {"model": ErrorResponse}, **INSPECTION_ERRORS})
def explain_inspection(request: Request, id: UUID) -> ExplanationResponse:
    """Generate or reuse a Grad-CAM heatmap for the saved prediction."""
    service = request.app.state.explanation_service
    if service is None:
        raise ApiError(503, "EXPLANATION_UNAVAILABLE", "The explanation service is unavailable.")
    return service.explain(id, request_id=get_request_id(request))


def _retained_heatmap(request: Request, id: UUID) -> Iterator[BinaryIO]:
    state = request.app.state
    with open_heatmap(state.database_engine, state.storage, id, request_id=get_request_id(request)) as stream:
        yield stream


@router.get(
    "/{id}/gradcam",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}},
        **INSPECTION_ERRORS,
    },
)
def get_inspection_heatmap(stream: Annotated[BinaryIO, Depends(_retained_heatmap)]) -> StreamingResponse:
    """Stream a previously generated heatmap."""
    return _stream_image(stream, "image/png")
