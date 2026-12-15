from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, NonNegativeInt

from app.schemas.model import Probability


class ClassCounts(BaseModel):
    sample_count: NonNegativeInt
    defective_count: NonNegativeInt
    non_defective_count: NonNegativeInt
    observed_defect_rate: Probability | None


class InspectionTrendPoint(ClassCounts):
    date_utc: date


class InspectionTrends(BaseModel):
    sample_count: NonNegativeInt
    daily: list[InspectionTrendPoint]


class ScoreBucket(BaseModel):
    lower_bound: Probability
    upper_bound: Probability
    upper_inclusive: bool
    sample_count: NonNegativeInt


class InspectionDistribution(ClassCounts):
    score_buckets: list[ScoreBucket]
    verified_count: NonNegativeInt
    verified_coverage: Probability | None


Milliseconds = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class InferenceLatencyStats(BaseModel):
    sample_count: NonNegativeInt
    mean_inference_ms: Milliseconds | None
    p50_inference_ms: Milliseconds | None
    p95_inference_ms: Milliseconds | None


class InferenceLatencyPoint(InferenceLatencyStats):
    date_utc: date


class InspectionLatency(InferenceLatencyStats):
    daily: list[InferenceLatencyPoint]
