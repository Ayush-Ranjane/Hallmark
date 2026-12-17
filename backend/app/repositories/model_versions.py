from struct import pack
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection, Engine

from app.db.models import ModelVersion
from app.ml.artifact_metadata import MODEL_FILENAME


class ModelMetadata(Protocol):
    @property
    def config(self) -> dict: ...

    @property
    def threshold(self) -> float: ...

    @property
    def artifact_sha256(self) -> str: ...


class ModelRegistrationError(RuntimeError):
    pass


def model_version_id(connection: Connection, predictor: ModelMetadata) -> UUID:
    config = predictor.config
    table = ModelVersion.__table__
    row = connection.execute(
        select(
            table.c.id,
            table.c.architecture,
            # Poolers can round the text output of double precision values.
            func.pg_catalog.float8send(table.c.threshold).label("threshold_bytes"),
            table.c.artifact_sha256,
            table.c.config,
        )
        .where(table.c.version == config["model_version"])
    ).one_or_none()
    if (
        row is None
        or row.architecture != config["model_name"]
        or row.threshold_bytes != pack("!d", predictor.threshold)
        or row.artifact_sha256 != predictor.artifact_sha256
        or row.config != config
    ):
        raise ModelRegistrationError("The loaded model does not match a registered model version")
    return row.id


def register_model_version(engine: Engine, predictor: ModelMetadata) -> UUID:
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
