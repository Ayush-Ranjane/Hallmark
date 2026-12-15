from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, NonNegativeInt, PositiveInt, StringConstraints, model_validator

from app.schemas.feedback import InspectionReview
from app.schemas.prediction import PredictionResponse


class InspectionScope(BaseModel):
    model_version: str | None = None
    start: AwareDatetime | None = Field(default=None, description="Inclusive start timestamp with timezone.")
    end: AwareDatetime | None = Field(default=None, description="Exclusive end timestamp with timezone.")

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.start is not None and self.end is not None and self.start >= self.end:
            raise ValueError("Start must be earlier than end")
        return self


class InspectionFilters(InspectionScope):
    page: PositiveInt = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 25
    q: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] | None = None
    predicted_class: Annotated[int, Field(ge=0, le=1)] | None = None
    sort: Literal["newest", "oldest"] = "newest"


class InspectionSummary(PredictionResponse):
    inspection_id: UUID
    batch_id: UUID | None


class InspectionDetail(InspectionSummary):
    width: PositiveInt
    height: PositiveInt
    size_bytes: NonNegativeInt
    media_type: Literal["image/jpeg", "image/png"]
    image_available: bool
    current_review: InspectionReview | None
    explanation_available: bool
    explanation_version: str | None


class InspectionPage(BaseModel):
    items: list[InspectionSummary]
    page: PositiveInt
    page_size: PositiveInt
    total: NonNegativeInt
