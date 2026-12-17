import logging
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager

import torch
from fastapi import FastAPI

from app.api import analytics, dashboard, health, inspections, models, predictions, reports
from app.core.config import Settings
from app.core.errors import register_error_handlers
from app.core.http import APIRequestContext
from app.core.upload_limit import PredictionUploadLimit
from app.db.session import create_runtime_engine
from app.ml.predictor import TorchScriptPredictor
from app.services.explanations import ExplanationService
from app.services.inspection import InspectionService
from app.storage.local import LocalStorage


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    logging.basicConfig(level=settings.log_level)
    logging.getLogger("app").setLevel(settings.log_level)
    torch.set_num_threads(4)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    app.state.settings = settings
    app.state.predictor = None
    app.state.storage = None
    try:
        app.state.predictor = TorchScriptPredictor(
            settings.artifact_dir,
            batch_size=settings.inference_batch_size,
        )
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        logger.exception("Model initialization failed")

    with ExitStack() as resources:
        try:
            if settings.storage_backend == "supabase":
                from app.storage.supabase import SupabaseStorage

                storage = SupabaseStorage(settings)
                resources.callback(storage.close)
                app.state.storage = storage
            else:
                app.state.storage = LocalStorage(settings.local_storage_dir)
        except OSError:
            logger.exception("Storage initialization failed")

        engine = create_runtime_engine(settings) if settings.database_url is not None else None
        if engine is not None:
            resources.callback(engine.dispose)
        app.state.database_engine = engine
        app.state.inspection_service = None
        app.state.explanation_service = None
        if engine is not None and app.state.predictor is not None and app.state.storage is not None:
            app.state.inspection_service = InspectionService(
                settings, app.state.predictor, engine, app.state.storage,
            )
            app.state.explanation_service = ExplanationService(
                settings.artifact_dir, app.state.predictor, engine, app.state.storage,
            )
        yield


app = FastAPI(
    title="Hallmark API",
    description="Local steel surface inspection, human review, analytics, and reporting.",
    lifespan=lifespan,
)
register_error_handlers(app)
app.add_middleware(PredictionUploadLimit)
app.add_middleware(APIRequestContext)
app.include_router(health.router)
app.include_router(models.router)
app.include_router(predictions.router)
app.include_router(inspections.router)
app.include_router(dashboard.router)
app.include_router(analytics.router)
app.include_router(reports.router)
