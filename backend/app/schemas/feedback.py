from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


FeedbackStatus = Literal["confirmed_defective", "confirmed_non_defective", "uncertain"]


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: FeedbackStatus
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, notes: str | None) -> str | None:
        if notes is not None and "\0" in notes:
            raise ValueError("Notes must not contain a null character")
        return notes


class InspectionReview(BaseModel):
    review_id: UUID
    status: FeedbackStatus
    actual_class: Literal[0, 1] | None
    notes: str | None
    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class FeedbackResponse(InspectionReview):
    inspection_id: UUID
