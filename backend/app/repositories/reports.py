from uuid import UUID

from sqlalchemy import func, select, true
from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.orm import Session

from app.db.models import Inspection, Report
from app.repositories.inspections import apply_inspection_scope, inspection_summaries, latest_inspection_review
from app.schemas.reports import ReportFilters, ReportPageQuery


def report_rows(engine: Engine, filters: ReportFilters, limit: int) -> list[RowMapping]:
    latest_review = latest_inspection_review()
    query = apply_inspection_scope(
        inspection_summaries()
        .add_columns(Inspection.model_id, latest_review.c.review_status, latest_review.c.review_class,
                     latest_review.c.review_notes)
        .outerjoin(latest_review, true()),
        filters,
    )
    if filters.predicted_class is not None:
        query = query.where(Inspection.predicted_class == filters.predicted_class)
    query = query.order_by(Inspection.created_at.desc(), Inspection.id.desc()).limit(limit + 1)
    with engine.begin() as connection:
        connection.execute(select(func.set_config("statement_timeout", "5s", True)))
        return list(connection.execute(query).mappings())


def insert_report(engine: Engine, report: Report) -> None:
    with Session(engine) as session, session.begin():
        session.add(report)


def _report_metadata():
    return select(Report.id.label("report_id"), Report.format, Report.filters, Report.row_count, Report.created_at)


def find_reports(engine: Engine, page: ReportPageQuery) -> tuple[list[RowMapping], int]:
    offset = (page.page - 1) * page.page_size
    query = _report_metadata().order_by(Report.created_at.desc(), Report.id.desc())
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
        total = connection.execute(select(func.count()).select_from(Report)).scalar_one()
        if offset >= total:
            return [], total
        rows = connection.execute(query.offset(offset).limit(page.page_size)).mappings()
        return list(rows), total


def find_report_file(engine: Engine, report_id: UUID) -> RowMapping | None:
    query = select(Report.format, Report.storage_key).where(Report.id == report_id)
    with engine.connect() as connection:
        return connection.execute(query).mappings().one_or_none()
