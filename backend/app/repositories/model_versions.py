from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection, Engine

from app.db.models import ModelVersion
from app.ml.predictor import MODEL_FILENAME, TorchScriptPredictor


class ModelRegistrationError(RuntimeError):
    pass


def model_version_id(connection: Connection, predictor: TorchScriptPredictor) -> UUID:
    config = predictor.config
    table = ModelVersion.__table__
    row = connection.execute(
        select(table.c.id, table.c.architecture, table.c.threshold, table.c.artifact_sha256, table.c.config)
        .where(table.c.version == config["model_version"])
    ).one_or_none()
    if (
        row is None
        or row.architecture != config["model_name"]
        or row.threshold != predictor.threshold
        or row.artifact_sha256 != predictor.artifact_sha256
        or row.config != config
    ):
        raise ModelRegistrationError("The loaded model does not match a registered model version")
    return row.id


def register_model_version(engine: Engine, predictor: TorchScriptPredictor) -> UUID:
    config = predictor.config
    with engine.begin() as connection:
        connection.execute(
            insert(ModelVersion).values(
                version=config["model_version"],
                architecture=config["model_name"],
                threshold=predictor.threshold,
                artifact_uri=MODEL_FILENAME,
                artifact_sha256=predictor.artifact_sha256,
                config=config,
            ).on_conflict_do_nothing(index_elements=[ModelVersion.version])
        )
        return model_version_id(connection, predictor)
