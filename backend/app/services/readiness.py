import logging

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import probe_database
from app.ml.predictor import TorchScriptPredictor
from app.repositories.model_versions import ModelRegistrationError, model_version_id
from app.storage.base import StorageBackend


logger = logging.getLogger(__name__)


def database_ready(engine: Engine | None, predictor: TorchScriptPredictor | None) -> bool:
    if engine is None:
        return False
    try:
        with engine.connect() as connection:
            probe_database(connection)
            if predictor is not None:
                model_version_id(connection, predictor)
    except (SQLAlchemyError, ModelRegistrationError):
        logger.warning("Database readiness probe failed", exc_info=True)
        return False
    return True


def storage_ready(storage: StorageBackend | None) -> bool:
    if storage is None:
        return False
    try:
        storage.probe()
    except OSError:
        logger.warning("Storage readiness probe failed", exc_info=True)
        return False
    return True
