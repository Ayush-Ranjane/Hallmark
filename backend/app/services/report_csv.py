import csv
from datetime import datetime
from io import StringIO
from unicodedata import category
from uuid import UUID

from sqlalchemy.engine import RowMapping

from app.schemas.reports import ReportFilters
from app.services.report_data import REPORT_LIMITATIONS, summarize_report_rows, utc_text


def _spreadsheet_text(value: str | None) -> str:
    if not value:
        return ""
    leading = value.lstrip(" ")[:1]
    if value.lstrip()[:1] in ("=", "+", "-", "@") or (leading and category(leading) in {"Cc", "Cf"}):
        return "'" + value
    return value


def render_csv(
    rows: list[RowMapping], report_id: UUID, created_at: datetime, filters: ReportFilters,
) -> bytes:
    counts = summarize_report_rows(rows)
    metadata = {
        "report_id": str(report_id),
        "report_created_at": utc_text(created_at),
        "filter_start": utc_text(filters.start),
        "filter_end": utc_text(filters.end),
        "filter_model_version": _spreadsheet_text(filters.model_version),
        "filter_predicted_class": filters.predicted_class,
        "row_count": counts.total,
        "defective_count": counts.defective,
        "non_defective_count": counts.non_defective,
        "reviewed_count": counts.reviewed,
        "verified_count": counts.verified,
        "limitations": REPORT_LIMITATIONS,
    }
    fields = (
        "inspection_id", "filename", "created_at", "predicted_class", "label",
        "defect_probability", "threshold", "inference_time_ms", "model_version",
        "review_status", "actual_class", "review_notes",
    )
    with StringIO(newline="") as output:
        writer = csv.DictWriter(output, fieldnames=[*metadata, *fields])
        writer.writeheader()
        for row in rows:
            writer.writerow({
                **metadata,
                "inspection_id": row["inspection_id"],
                "filename": _spreadsheet_text(row["filename"]),
                "created_at": utc_text(row["created_at"]),
                "predicted_class": row["predicted_class"],
                "label": _spreadsheet_text(row["label"]),
                "defect_probability": row["defect_probability"],
                "threshold": row["threshold"],
                "inference_time_ms": row["inference_time_ms"],
                "model_version": _spreadsheet_text(row["model_version"]),
                "review_status": row["review_status"],
                "actual_class": row["review_class"],
                "review_notes": _spreadsheet_text(row["review_notes"]),
            })
        return output.getvalue().encode("utf-8-sig")
