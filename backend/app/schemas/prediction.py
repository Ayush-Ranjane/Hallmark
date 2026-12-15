from datetime import datetime, timezone
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    NonNegativeInt,
    PositiveInt,
    field_validator,
    model_validator,
)

from app.schemas.errors import ItemError
from app.schemas.model import Probability


class PredictionResponse(BaseModel):
    inspection_id: UUID | None
    filename: str
    predicted_class: Literal[0, 1]
    label: Literal["Non-defective", "Defective"]
    defect_probability: Probability = Field(description="Raw sigmoid defect score.")
    threshold: Probability
    inference_time_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    model_version: str
    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class BatchItem(BaseModel):
    input_index: NonNegativeInt
    filename: str


class BatchSuccess(BatchItem):
    status: Literal["success"]
    prediction: PredictionResponse


class BatchFailure(BatchItem):
    status: Literal["failed"]
    error: ItemError


BatchResult = Annotated[BatchSuccess | BatchFailure, Field(discriminator="status")]


class BatchPredictionResponse(BaseModel):
    batch_id: UUID
    status: Literal["completed", "partial_failure", "failed"]
    total_images: PositiveInt
    success_count: NonNegativeInt
    failure_count: NonNegativeInt
    results: list[BatchResult]

    @model_validator(mode="after")
    def validate_summary(self) -> Self:
        if len(self.results) != self.total_images:
            raise ValueError("The result count must match total_images")

        if any(item.input_index != index for index, item in enumerate(self.results)):
            raise ValueError("Batch results must follow input order")

        successes = sum(item.status == "success" for item in self.results)
        failures = self.total_images - successes
        if (self.success_count, self.failure_count) != (successes, failures):
            raise ValueError("Batch counts must match the item outcomes")

        if successes == 0:
            expected = "failed"
        elif failures == 0:
            expected = "completed"
        else:
            expected = "partial_failure"
        if self.status != expected:
            raise ValueError("Batch status must match the item outcomes")
        return self
