from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.engine import RowMapping


REPORT_LIMITATIONS = "Predicted labels are model outputs. Human review is present only when recorded."


@dataclass(frozen=True)
class ReportCounts:
    total: int
    defective: int
    non_defective: int
    reviewed: int
    verified: int


def summarize_report_rows(rows: list[RowMapping]) -> ReportCounts:
    defective = sum(row["predicted_class"] == 1 for row in rows)
    return ReportCounts(
        total=len(rows),
        defective=defective,
        non_defective=len(rows) - defective,
        reviewed=sum(row["review_status"] is not None for row in rows),
        verified=sum(row["review_class"] is not None for row in rows),
    )


def utc_text(value: datetime | None) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if value else ""
