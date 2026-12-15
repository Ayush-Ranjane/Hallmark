from uuid import UUID

from sqlalchemy import SmallInteger, Text, insert, literal, select
from sqlalchemy.engine import Engine, RowMapping

from app.db.models import Inspection, InspectionFeedback
from app.schemas.feedback import FeedbackStatus


def append_feedback(
    engine: Engine,
    inspection_id: UUID,
    status: FeedbackStatus,
    actual_class: int | None,
    notes: str | None,
) -> RowMapping | None:
    review = InspectionFeedback.__table__
    source = select(
        Inspection.id,
        literal(status, Text),
        literal(actual_class, SmallInteger),
        literal(notes, Text),
    ).where(Inspection.id == inspection_id)
    statement = (
        insert(review)
        .from_select(["inspection_id", "status", "actual_class", "notes"], source)
        .returning(
            review.c.id.label("review_id"), review.c.inspection_id, review.c.status,
            review.c.actual_class, review.c.notes, review.c.created_at,
        )
    )
    with engine.begin() as connection:
        return connection.execute(statement).mappings().one_or_none()
