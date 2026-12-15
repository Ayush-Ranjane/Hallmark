from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class ExplanationResponse(BaseModel):
    inspection_id: UUID
    model_version: str
    method: Literal["grad-cam"] = "grad-cam"
    explanation_version: str
    target_layer: str
    target_class: Literal[0, 1]
    target_logit: Literal["defect_logit", "negated_defect_logit"]
    image_url: str
    cached: bool
