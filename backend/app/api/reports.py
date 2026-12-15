from collections.abc import Iterator
from functools import partial
from typing import Annotated, BinaryIO
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.core.errors import get_request_id
from app.schemas.errors import ErrorResponse
from app.schemas.reports import REPORT_MEDIA_TYPES, ReportMetadata, ReportPage, ReportPageQuery, ReportRequest
from app.services.reporting import generate_report, list_reports, open_report


router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)


@router.get("")
def report_history(request: Request, page: Annotated[ReportPageQuery, Query()]) -> ReportPage:
    """List the generated reports."""
    return list_reports(request.app.state.database_engine, page, request_id=get_request_id(request))


@router.post("/generate", status_code=201, responses={
    400: {"model": ErrorResponse}, 413: {"model": ErrorResponse},
})
def create_report(request: Request, report: ReportRequest) -> ReportMetadata:
    """Generate and save a CSV or PDF report from filtered inspections."""
    state = request.app.state
    return generate_report(
        state.database_engine, state.storage, report, state.settings.max_report_rows,
        request_id=get_request_id(request),
    )


def _retained_report(request: Request, id: UUID) -> Iterator[tuple[BinaryIO, str]]:
    state = request.app.state
    stream, format_ = open_report(state.database_engine, state.storage, id, request_id=get_request_id(request))
    with stream:
        yield stream, format_


@router.get(
    "/{id}/download",
    response_class=StreamingResponse,
    responses={
        200: {"content": {
            media: {"schema": {"type": "string", "format": "binary"}}
            for media in REPORT_MEDIA_TYPES.values()
        }},
        404: {"model": ErrorResponse},
    },
)
def download_report(
    id: UUID, report_file: Annotated[tuple[BinaryIO, str], Depends(_retained_report)],
) -> StreamingResponse:
    """Download a saved report as an attachment."""
    stream, format_ = report_file
    return StreamingResponse(
        iter(partial(stream.read, 64 * 1024), b""),
        media_type=REPORT_MEDIA_TYPES[format_],
        headers={
            "Content-Disposition": f'attachment; filename="hallmark-report-{id}.{format_}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
