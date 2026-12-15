from fastapi import APIRouter, Request, Response

from app.schemas.health import HealthResponse
from app.services.readiness import database_ready, storage_ready


router = APIRouter(tags=["System"])


@router.get(
    "/health",
    responses={503: {"model": HealthResponse, "description": "A required dependency is unavailable"}},
)
def health(request: Request, response: Response) -> HealthResponse:
    """Report the current readiness of the model, PostgreSQL, and storage."""
    state = request.app.state
    predictor = state.predictor
    model_ok = predictor is not None
    database_ok = database_ready(state.database_engine, predictor)
    storage_ok = storage_ready(state.storage)
    ready = model_ok and database_ok and storage_ok
    if not ready:
        response.status_code = 503

    return HealthResponse(
        status="ready" if ready else "not_ready",
        model_ready=model_ok,
        database_ready=database_ok,
        storage_ready=storage_ok,
        model_version=predictor.config["model_version"] if predictor is not None else None,
    )
