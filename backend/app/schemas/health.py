from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    model_ready: bool
    database_ready: bool
    storage_ready: bool
    model_version: str | None
