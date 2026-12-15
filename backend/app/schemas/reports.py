from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, field_validator

from app.schemas.inspection import InspectionScope


ReportFormat = Literal["csv", "pdf"]
REPORT_MEDIA_TYPES = {"csv": "text/csv", "pdf": "application/pdf"}


class ReportFilters(InspectionScope):
    model_config = ConfigDict(extra="forbid")

    predicted_class: Literal[0, 1] | None = None


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: ReportFormat
    filters: ReportFilters = Field(default_factory=ReportFilters)


class ReportMetadata(BaseModel):
    report_id: UUID
    format: ReportFormat
    filters: ReportFilters
    row_count: NonNegativeInt
    created_at: AwareDatetime
    download_url: str

    @field_validator("created_at")
    @classmethod
    def normalize_time(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class ReportPageQuery(BaseModel):
    page: PositiveInt = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 25


class ReportPage(BaseModel):
    items: list[ReportMetadata]
    page: PositiveInt
    page_size: PositiveInt
    total: NonNegativeInt
