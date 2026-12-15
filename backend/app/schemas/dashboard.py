from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, NonNegativeInt

from app.schemas.inspection import InspectionScope, InspectionSummary
from app.schemas.model import Probability


class DashboardFilters(InspectionScope):
    recent_limit: Annotated[int, Field(ge=1, le=25)] = 10


class InspectionVolumePoint(BaseModel):
    date_utc: date
    inspection_count: NonNegativeInt


class DashboardSummary(BaseModel):
    total_inspections: NonNegativeInt
    defective_count: NonNegativeInt
    non_defective_count: NonNegativeInt
    observed_defect_rate: Probability | None = Field(
        description="Defective predictions divided by saved inspections, or null when there are none.",
    )
    volume_trend: list[InspectionVolumePoint]
    recent_inspections: list[InspectionSummary]
