from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile

from app.core.errors import ApiError, get_request_id
from app.schemas.errors import ErrorResponse
from app.schemas.prediction import BatchPredictionResponse, PredictionResponse
from app.services.inspection import InspectionService


router = APIRouter(tags=["Predictions"])
PREDICTION_ERRORS = {code: {"model": ErrorResponse} for code in (400, 413, 415, 422, 429, 500, 503)}


def _inspection_service(request: Request) -> InspectionService:
    service = request.app.state.inspection_service
    if service is None:
        raise ApiError(503, "SERVICE_UNAVAILABLE", "Inspection dependencies are unavailable.")
    return service


@router.post(
    "/predict",
    form_limits={"max_files": 1, "max_fields": 0},
    responses=PREDICTION_ERRORS,
)
def predict(request: Request, file: Annotated[UploadFile, File()]) -> PredictionResponse:
    """Validate, classify, and save a single uploaded steel image."""
    return _inspection_service(request).predict_one(file, request_id=get_request_id(request))


@router.post(
    "/predict/batch",
    form_limits={"max_fields": 0},
    responses=PREDICTION_ERRORS,
)
def predict_batch(request: Request, files: Annotated[list[UploadFile], File()]) -> BatchPredictionResponse:
    """Inspect an ordered set of images and report each file's outcome."""
    return _inspection_service(request).predict_batch(files, request_id=get_request_id(request))
