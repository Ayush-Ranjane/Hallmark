from pydantic import BaseModel, JsonValue


class ItemError(BaseModel):
    code: str
    message: str


class ErrorDetail(ItemError):
    request_id: str
    details: JsonValue = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
