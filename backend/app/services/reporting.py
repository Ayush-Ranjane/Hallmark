import logging
from datetime import datetime, timezone
from io import BytesIO
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.core.errors import ApiError
from app.db.models import Report
from app.repositories.reports import find_report_file, find_reports, insert_report, report_rows
from app.schemas.reports import REPORT_MEDIA_TYPES, ReportMetadata, ReportPage, ReportPageQuery, ReportRequest
from app.services.report_csv import render_csv
from app.services.report_pdf import render_pdf
from app.storage.base import StorageBackend


logger = logging.getLogger(__name__)


def _download_url(report_id: UUID) -> str:
    return f"/reports/{report_id}/download"


def generate_report(
    engine: Engine | None,
    storage: StorageBackend | None,
    request: ReportRequest,
    max_rows: int,
    *,
    request_id: str,
) -> ReportMetadata:
    if engine is None or storage is None:
        raise ApiError(503, "SERVICE_UNAVAILABLE", "Report generation is unavailable.")
    try:
        rows = report_rows(engine, request.filters, max_rows)
    except SQLAlchemyError:
        logger.exception("Could not query report rows request_id=%s", request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Report data is unavailable.") from None

    if not rows:
        raise ApiError(422, "NO_MATCHING_INSPECTIONS", "No inspections match the report filters.")
    if len(rows) > max_rows:
        raise ApiError(413, "REPORT_ROW_LIMIT", "Too many inspections match. Narrow the report filters.")

    report_id = uuid4()
    created_at = datetime.now(timezone.utc)
    storage_key = f"reports/{request.format}/{report_id}.{request.format}"
    metadata = ReportMetadata(
        report_id=report_id, format=request.format, filters=request.filters,
        row_count=len(rows), created_at=created_at, download_url=_download_url(report_id),
    )
    render = render_pdf if request.format == "pdf" else render_csv
    try:
        with BytesIO(render(rows, report_id, created_at, request.filters)) as output:
            storage.save(storage_key, output)
    except OSError:
        logger.exception("Could not store report %s request_id=%s", report_id, request_id)
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The report file could not be saved.") from None

    report = Report(
        id=report_id,
        model_id=rows[0]["model_id"] if request.filters.model_version is not None else None,
        format=request.format,
        filters=request.filters.model_dump(mode="json"),
        row_count=len(rows),
        storage_key=storage_key,
        created_at=created_at,
    )
    try:
        insert_report(engine, report)
    except SQLAlchemyError as exc:
        logger.exception("Could not save report metadata %s request_id=%s", report_id, request_id)
        if not (isinstance(exc, DBAPIError) and exc.connection_invalidated):
            try:
                storage.delete(storage_key)
            except OSError:
                logger.exception("Could not clean up report file %s request_id=%s", report_id, request_id)
        raise ApiError(503, "REPORT_NOT_CONFIRMED", "The report save could not be confirmed.") from None
    return metadata


def list_reports(engine: Engine | None, page: ReportPageQuery, *, request_id: str) -> ReportPage:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Report history is unavailable.")
    try:
        rows, total = find_reports(engine, page)
    except SQLAlchemyError:
        logger.exception("Could not query report history request_id=%s", request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Report history is unavailable.") from None
    return ReportPage(
        items=[ReportMetadata.model_validate({**row, "download_url": _download_url(row["report_id"])}) for row in rows],
        page=page.page, page_size=page.page_size, total=total,
    )


def open_report(
    engine: Engine | None, storage: StorageBackend | None, report_id: UUID, *, request_id: str,
) -> tuple[BinaryIO, str]:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "The report is unavailable.")
    try:
        row = find_report_file(engine, report_id)
    except SQLAlchemyError:
        logger.exception("Could not read report metadata %s request_id=%s", report_id, request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "The report is unavailable.") from None
    if row is None:
        raise ApiError(404, "REPORT_NOT_FOUND", "The report was not found.")
    if storage is None:
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The report file is unavailable.")
    if row["format"] not in REPORT_MEDIA_TYPES:
        raise ApiError(503, "REPORT_UNAVAILABLE", "The stored report format is unavailable.")
    try:
        return storage.read(row["storage_key"]), row["format"]
    except FileNotFoundError:
        raise ApiError(404, "REPORT_FILE_NOT_FOUND", "The retained report file was not found.") from None
    except (OSError, ValueError):
        logger.exception("Could not open report %s request_id=%s", report_id, request_id)
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The report file is unavailable.") from None
