import logging
from collections.abc import Mapping
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.errors import ErrorDetail, ErrorResponse


logger = logging.getLogger(__name__)
HTTP_ERRORS = {
    400: ("BAD_REQUEST", "The request body could not be read."),
    404: ("NOT_FOUND", "The requested resource was not found."),
    405: ("METHOD_NOT_ALLOWED", "This method is not allowed for the requested resource."),
    413: ("PAYLOAD_TOO_LARGE", "The request exceeds the upload limits."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "The request uses an unsupported media type."),
    422: ("VALIDATION_ERROR", "The request does not match the expected schema."),
    429: ("TOO_MANY_REQUESTS", "The service is busy. Try again later."),
    500: ("INTERNAL_ERROR", "An unexpected server error occurred."),
    503: ("SERVICE_UNAVAILABLE", "A required service is unavailable."),
}


class ApiError(HTTPException):
    """An application error with a message intended for the client."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(status_code=status_code, detail=message)
        self.code = code
        self.message = message


def get_request_id(request: Request) -> str:
    if not hasattr(request.state, "request_id"):
        request.state.request_id = str(uuid4())
    return request.state.request_id


def _error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    request_id = get_request_id(request)
    envelope = ErrorResponse(
        error=ErrorDetail(code=code, message=message, request_id=request_id),
    )
    response = JSONResponse(
        envelope.model_dump(mode="json"), status_code=status_code, headers=headers,
    )
    response.headers["X-Request-ID"] = request_id
    return response


def unexpected_error_response(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled API error request_id=%s", get_request_id(request), exc_info=exc)
    return _error_response(request, 500, *HTTP_ERRORS[500])


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def handle_http(request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc, ApiError):
            code, message = exc.code, exc.message
        else:
            code, message = HTTP_ERRORS.get(exc.status_code, ("HTTP_ERROR", "The request failed."))
        return _error_response(request, exc.status_code, code, message, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        status = 400 if any(error["type"] == "json_invalid" for error in exc.errors()) else 422
        return _error_response(request, status, *HTTP_ERRORS[status])

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        return unexpected_error_response(request, exc)
