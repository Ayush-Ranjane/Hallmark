from fastapi import APIRouter, Request

from app.core.errors import ApiError
from app.schemas.errors import ErrorResponse
from app.schemas.model import ModelInfoResponse, PreprocessingInfo


router = APIRouter(prefix="/model", tags=["Model"])


@router.get(
    "/info",
    responses={503: {"model": ErrorResponse, "description": "The model could not be loaded"}},
)
def model_info(request: Request) -> ModelInfoResponse:
    """Return metadata and preprocessing settings from the loaded model."""
    predictor = request.app.state.predictor
    if predictor is None:
        raise ApiError(503, "MODEL_UNAVAILABLE", "The model is unavailable.")

    config = predictor.config
    return ModelInfoResponse(
        model_name=config["model_name"],
        model_version=config["model_version"],
        threshold=predictor.threshold,
        class_mapping=config["class_mapping"],
        device="cpu",
        precision=config["precision"],
        preprocessing=PreprocessingInfo.model_validate(config),
    )
