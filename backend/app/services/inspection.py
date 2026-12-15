import logging
from collections.abc import Iterator
from contextlib import contextmanager
from threading import BoundedSemaphore
from time import perf_counter
from uuid import UUID, uuid4

from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from starlette.datastructures import UploadFile

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.uploads import ValidatedImage, validate_batch_limits, validate_image
from app.db.models import Inspection
from app.ml.predictor import Prediction, TorchScriptPredictor
from app.repositories.inspections import create_batch, finish_batch, persist_inspection
from app.repositories.model_versions import ModelRegistrationError, model_version_id
from app.schemas.errors import ItemError
from app.schemas.prediction import BatchFailure, BatchPredictionResponse, BatchResult, BatchSuccess, PredictionResponse
from app.storage.base import StorageBackend


logger = logging.getLogger(__name__)


class InspectionCommitUnknown(ApiError):
    """The database connection closed before commit could be confirmed."""


class InspectionService:
    def __init__(
        self,
        settings: Settings,
        predictor: TorchScriptPredictor,
        engine: Engine,
        storage: StorageBackend,
    ) -> None:
        self.settings = settings
        self.predictor = predictor
        self.engine = engine
        self.storage = storage
        self.inference_slots = BoundedSemaphore(settings.inference_concurrency)

    @contextmanager
    def _inference_slot(self) -> Iterator[None]:
        if not self.inference_slots.acquire(blocking=False):
            raise ApiError(429, "INFERENCE_BUSY", "The inference service is busy. Try again later.")
        try:
            yield
        finally:
            self.inference_slots.release()

    def _registered_model(self, request_id: str) -> UUID:
        try:
            with self.engine.connect() as connection:
                return model_version_id(connection, self.predictor)
        except (SQLAlchemyError, ModelRegistrationError):
            logger.exception("Could not verify the deployed model registration request_id=%s", request_id)
            raise ApiError(503, "MODEL_RECORD_UNAVAILABLE", "The model registration is unavailable.") from None

    def predict_one(self, upload: UploadFile, *, request_id: str) -> PredictionResponse:
        with self._inference_slot():
            image = validate_image(upload, self.settings)
            model_id = self._registered_model(request_id)
            started = perf_counter()
            prediction = self.predictor.predict(image.stream)
            elapsed_ms = (perf_counter() - started) * 1000
        return self._save_prediction(image, prediction, elapsed_ms, model_id, request_id=request_id)

    def predict_batch(self, uploads: list[UploadFile], *, request_id: str) -> BatchPredictionResponse:
        validate_batch_limits(uploads, self.settings)
        outcomes: dict[int, BatchResult] = {}
        pending: list[tuple[int, ValidatedImage, Prediction, float]] = []

        with self._inference_slot():
            model_id = self._registered_model(request_id)
            try:
                batch_id = create_batch(self.engine, len(uploads))
            except SQLAlchemyError:
                logger.exception("Could not create inspection batch request_id=%s", request_id)
                raise ApiError(503, "BATCH_NOT_CONFIRMED", "The batch save could not be confirmed.") from None

            valid = []
            for index, upload in enumerate(uploads):
                try:
                    valid.append((index, validate_image(upload, self.settings)))
                except ApiError as error:
                    filename = None if error.code == "INVALID_FILENAME" else upload.filename
                    outcomes[index] = self._batch_failure(index, filename or "Unnamed image", error)

            batch_size = self.predictor.batch_size
            for start in range(0, len(valid), batch_size):
                group = valid[start:start + batch_size]
                started = perf_counter()
                try:
                    predictions = self.predictor.predict_batch(image.stream for _, image in group)
                except (RuntimeError, FloatingPointError):
                    logger.exception("Batch inference failed batch_id=%s request_id=%s", batch_id, request_id)
                    error = ApiError(500, "INFERENCE_FAILED", "Image inference failed.")
                    for index, image in group:
                        outcomes[index] = self._batch_failure(index, image.filename, error)
                    continue

                elapsed_per_image = (perf_counter() - started) * 1000 / len(group)
                for (index, image), prediction in zip(group, predictions, strict=True):
                    pending.append((index, image, prediction, elapsed_per_image))

        for index, image, prediction, elapsed_ms in pending:
            try:
                response = self._save_prediction(
                    image, prediction, elapsed_ms, model_id,
                    request_id=request_id, batch_id=batch_id, input_index=index,
                )
                outcomes[index] = BatchSuccess(
                    input_index=index, filename=image.filename, status="success", prediction=response,
                )
            except InspectionCommitUnknown:
                # Leave the batch processing for reconciliation when a write may have committed.
                raise
            except ApiError as error:
                outcomes[index] = self._batch_failure(index, image.filename, error)

        results = [outcomes[index] for index in range(len(uploads))]
        failures = [item for item in results if isinstance(item, BatchFailure)]
        success_count = len(results) - len(failures)
        if not success_count:
            status = "failed"
        elif failures:
            status = "partial_failure"
        else:
            status = "completed"
        summary = BatchPredictionResponse(
            batch_id=batch_id,
            status=status,
            total_images=len(results),
            success_count=success_count,
            failure_count=len(failures),
            results=results,
        )
        try:
            finish_batch(
                self.engine, batch_id, status=summary.status, success_count=success_count,
                errors=[item.model_dump(mode="json") for item in failures],
            )
        except SQLAlchemyError:
            logger.exception("Could not finalize batch %s request_id=%s", batch_id, request_id)
            raise ApiError(503, "BATCH_NOT_CONFIRMED", "The batch save could not be confirmed.") from None
        return summary

    @staticmethod
    def _batch_failure(index: int, filename: str, error: ApiError) -> BatchFailure:
        return BatchFailure(
            input_index=index, filename=filename, status="failed",
            error=ItemError(code=error.code, message=error.message),
        )

    def _save_prediction(
        self,
        image: ValidatedImage,
        prediction: Prediction,
        elapsed_ms: float,
        model_id: UUID,
        *,
        request_id: str,
        batch_id: UUID | None = None,
        input_index: int | None = None,
    ) -> PredictionResponse:
        inspection_id = uuid4()
        storage_key = f"inspections/original_images/{inspection_id}.{image.extension}"
        record = Inspection(
            id=inspection_id,
            model_id=model_id,
            batch_id=batch_id,
            input_index=input_index,
            filename=image.filename,
            storage_key=storage_key,
            media_type=image.media_type,
            size_bytes=image.size_bytes,
            width=image.width,
            height=image.height,
            predicted_class=prediction.predicted_class,
            defect_score=prediction.defect_probability,
            threshold=prediction.threshold,
            inference_time_ms=elapsed_ms,
        )
        try:
            image.stream.seek(0)
            self.storage.save(storage_key, image.stream)
        except OSError:
            logger.exception("Could not store inspection image %s request_id=%s", inspection_id, request_id)
            raise ApiError(503, "STORAGE_UNAVAILABLE", "The inspection image could not be saved.") from None

        try:
            created_at = persist_inspection(self.engine, record)
        except SQLAlchemyError as exc:
            logger.exception("Could not persist inspection %s request_id=%s", inspection_id, request_id)
            if isinstance(exc, DBAPIError) and exc.connection_invalidated:
                logger.warning("Retaining image for inspection %s because commit may have succeeded", inspection_id)
                raise InspectionCommitUnknown(
                    503, "INSPECTION_NOT_CONFIRMED", "The inspection save could not be confirmed.",
                ) from None
            try:
                self.storage.delete(storage_key)
            except OSError:
                logger.exception("Could not clean up inspection image %s", inspection_id)
            raise ApiError(503, "INSPECTION_NOT_CONFIRMED", "The inspection save could not be confirmed.") from None

        return PredictionResponse(
            inspection_id=inspection_id,
            filename=image.filename,
            predicted_class=prediction.predicted_class,
            label=prediction.label,
            defect_probability=prediction.defect_probability,
            threshold=prediction.threshold,
            inference_time_ms=elapsed_ms,
            model_version=self.predictor.config["model_version"],
            created_at=created_at,
        )
