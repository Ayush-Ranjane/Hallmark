import logging
from uuid import UUID

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ApiError
from app.repositories.feedback import append_feedback
from app.schemas.feedback import FeedbackRequest, FeedbackResponse


logger = logging.getLogger(__name__)
ACTUAL_CLASSES = {"confirmed_defective": 1, "confirmed_non_defective": 0, "uncertain": None}


def create_feedback(
    engine: Engine | None, inspection_id: UUID, review: FeedbackRequest, *, request_id: str,
) -> FeedbackResponse:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection feedback is unavailable.")
    try:
        saved = append_feedback(engine, inspection_id, review.status, ACTUAL_CLASSES[review.status], review.notes)
    except SQLAlchemyError as exc:
        logger.error(
            "Could not save feedback for %s request_id=%s error_type=%s",
            inspection_id, request_id, type(exc).__name__,
        )
        raise ApiError(503, "FEEDBACK_NOT_CONFIRMED", "The feedback save could not be confirmed.") from None

    if saved is None:
        raise ApiError(404, "INSPECTION_NOT_FOUND", "The inspection was not found.")
    return FeedbackResponse.model_validate(saved)
