from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.engine import Engine, RowMapping

from app.db.models import Inspection, ModelVersion


def find_explanation_record(engine: Engine, inspection_id: UUID) -> RowMapping | None:
    query = (
        select(
            Inspection.storage_key, Inspection.width, Inspection.height, Inspection.predicted_class,
            Inspection.heatmap_key, Inspection.explanation_version,
            ModelVersion.version, ModelVersion.artifact_sha256,
        )
        .select_from(Inspection)
        .join(ModelVersion, ModelVersion.id == Inspection.model_id)
        .where(Inspection.id == inspection_id)
    )
    with engine.connect() as connection:
        return connection.execute(query).mappings().one_or_none()


def save_explanation_reference(engine: Engine, inspection_id: UUID, key: str, version: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            update(Inspection)
            .where(Inspection.id == inspection_id)
            .values(heatmap_key=key, explanation_version=version)
            .returning(Inspection.id)
        ).scalar_one()
