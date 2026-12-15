from typing import Annotated

from pydantic import BaseModel, Field, PositiveInt


Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class PreprocessingInfo(BaseModel):
    input_height: PositiveInt
    input_width: PositiveInt
    channels: PositiveInt
    color_mode: str
    interpolation: str
    antialias: bool
    normalization_mean: tuple[float, ...]
    normalization_std: tuple[float, ...]


class ModelInfoResponse(BaseModel):
    model_name: str
    model_version: str
    threshold: Probability
    class_mapping: dict[str, str]
    device: str
    precision: str
    preprocessing: PreprocessingInfo
