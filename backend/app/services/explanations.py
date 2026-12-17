import logging
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
from shutil import copyfileobj
from tempfile import SpooledTemporaryFile
from threading import Lock
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.core.errors import ApiError
from app.ml.gradcam import METHOD_VERSION, TARGET_LAYER, load_eager_model, render_heatmap
from app.ml.predictor import TorchScriptPredictor
from app.repositories.explanations import find_explanation_record, save_explanation_reference
from app.schemas.explanation import ExplanationResponse
from app.storage.base import StorageBackend


logger = logging.getLogger(__name__)


def _explanation_record(engine: Engine | None, inspection_id: UUID, request_id: str) -> RowMapping:
    if engine is None:
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection explanation metadata is unavailable.")
    try:
        row = find_explanation_record(engine, inspection_id)
    except SQLAlchemyError:
        logger.exception("Could not read explanation metadata request_id=%s", request_id)
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Inspection explanation metadata is unavailable.") from None
    if row is None:
        raise ApiError(404, "INSPECTION_NOT_FOUND", "The inspection was not found.")
    return row


def open_heatmap(
    engine: Engine | None, storage: StorageBackend | None, inspection_id: UUID, *, request_id: str,
) -> BinaryIO:
    row = _explanation_record(engine, inspection_id, request_id)
    if row["heatmap_key"] is None:
        raise ApiError(404, "EXPLANATION_NOT_FOUND", "No heatmap is available for this inspection.")
    if storage is None:
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The heatmap is unavailable.")
    try:
        return storage.read(row["heatmap_key"])
    except FileNotFoundError:
        raise ApiError(404, "EXPLANATION_NOT_FOUND", "The retained heatmap was not found.") from None
    except (OSError, ValueError):
        logger.exception("Could not open inspection heatmap request_id=%s", request_id)
        raise ApiError(503, "STORAGE_UNAVAILABLE", "The heatmap is unavailable.") from None


class ExplanationService:
    def __init__(
        self,
        artifact_dir: Path,
        predictor: TorchScriptPredictor,
        engine: Engine,
        storage: StorageBackend,
    ) -> None:
        self.artifact_dir = artifact_dir
        self.predictor = predictor
        self.engine = engine
        self.storage = storage
        self._model = None
        self._slot = Lock()

    def explain(self, inspection_id: UUID, *, request_id: str) -> ExplanationResponse:
        if not self._slot.acquire(blocking=False):
            raise ApiError(429, "EXPLANATION_BUSY", "The explanation service is busy. Try again later.")
        try:
            return self._explain(inspection_id, request_id)
        finally:
            self._slot.release()

    def _explain(self, inspection_id: UUID, request_id: str) -> ExplanationResponse:
        row = _explanation_record(self.engine, inspection_id, request_id)
        eager_hash = self.predictor.eager_artifact_sha256
        if eager_hash is None or row["artifact_sha256"] != self.predictor.artifact_sha256:
            raise ApiError(503, "EXPLANATION_UNAVAILABLE", "Matching explanation weights are unavailable.")

        version = f"{METHOD_VERSION}-{eager_hash}"
        key_prefix = f"heatmaps/gradcam/{inspection_id}/{version}"
        key = row["heatmap_key"]
        target_class = row["predicted_class"]
        try:
            cached = (
                key is not None
                and row["explanation_version"] == version
                and (key == f"{key_prefix}.png" or (key.startswith(f"{key_prefix}-") and key.endswith(".png")))
                and self.storage.exists(key)
            )
        except (OSError, ValueError):
            logger.exception("Could not check cached heatmap request_id=%s", request_id)
            raise ApiError(503, "STORAGE_UNAVAILABLE", "The heatmap is unavailable.") from None

        if not cached:
            key = f"{key_prefix}-{uuid4().hex}.png"
            self._generate_image(row, target_class, eager_hash, key, request_id)
            try:
                save_explanation_reference(self.engine, inspection_id, key, version)
            except SQLAlchemyError as exc:
                logger.exception("Could not save explanation metadata request_id=%s", request_id)
                if not (isinstance(exc, DBAPIError) and exc.connection_invalidated):
                    try:
                        self.storage.delete(key)
                    except OSError:
                        logger.exception("Could not clean up heatmap request_id=%s", request_id)
                raise ApiError(503, "EXPLANATION_NOT_CONFIRMED", "The heatmap save could not be confirmed.") from None

        return ExplanationResponse(
            inspection_id=inspection_id,
            model_version=row["version"],
            explanation_version=version,
            target_layer=TARGET_LAYER,
            target_class=target_class,
            target_logit="defect_logit" if target_class == 1 else "negated_defect_logit",
            image_url=f"/inspections/{inspection_id}/gradcam",
            cached=cached,
        )

    def _generate_image(
        self, row: RowMapping, target_class: int, eager_hash: str, key: str, request_id: str,
    ) -> None:
        try:
            source = self.storage.read(row["storage_key"])
        except FileNotFoundError:
            raise ApiError(404, "IMAGE_NOT_FOUND", "The retained original image was not found.") from None
        except (OSError, ValueError):
            logger.exception("Could not open original image for explanation request_id=%s", request_id)
            raise ApiError(503, "STORAGE_UNAVAILABLE", "The retained original image is unavailable.") from None

        with source, BytesIO() as output, ExitStack() as temporary:
            try:
                if not source.seekable():
                    original = temporary.enter_context(SpooledTemporaryFile(max_size=1024 * 1024))
                    copyfileobj(source, original, length=64 * 1024)
                    source.close()
                    original.seek(0)
                    source = original
                if self._model is None:
                    self._model = load_eager_model(self.artifact_dir, eager_hash)
                with render_heatmap(
                    self._model, self.predictor, source, target_class, (row["width"], row["height"]),
                ) as heatmap:
                    heatmap.save(output, format="PNG")
            except (OSError, ValueError, RuntimeError, KeyError, FloatingPointError):
                logger.exception("Could not generate Grad-CAM heatmap request_id=%s", request_id)
                raise ApiError(503, "EXPLANATION_UNAVAILABLE", "The inspection heatmap could not be generated.") from None

            try:
                output.seek(0)
                self.storage.save(key, output)
            except OSError:
                logger.exception("Could not store heatmap request_id=%s", request_id)
                raise ApiError(503, "STORAGE_UNAVAILABLE", "The generated heatmap could not be saved.") from None
