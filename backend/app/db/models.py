from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        str: Text(),
    }


class CreatedRecord:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ModelVersion(CreatedRecord, Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("version", name="uq_model_versions_version"),
        CheckConstraint("threshold BETWEEN 0 AND 1", name="ck_model_versions_threshold"),
    )

    version: Mapped[str]
    architecture: Mapped[str]
    threshold: Mapped[float] = mapped_column(Double)
    artifact_uri: Mapped[str]
    artifact_sha256: Mapped[str]
    config: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ModelMetric(CreatedRecord, Base):
    __tablename__ = "model_metrics"
    __table_args__ = (
        CheckConstraint("sample_count >= 0", name="ck_model_metrics_sample_count"),
        Index("ix_model_metrics_model_id", "model_id"),
    )

    model_id: Mapped[UUID] = mapped_column(ForeignKey("model_versions.id", ondelete="RESTRICT"))
    dataset_split: Mapped[str]
    sample_count: Mapped[int]
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    evaluated_at: Mapped[datetime | None]
    source: Mapped[str]


class InspectionBatch(CreatedRecord, Base):
    __tablename__ = "inspection_batches"
    __table_args__ = (
        CheckConstraint(
            "total_images >= 0 AND success_count >= 0 AND failure_count >= 0 "
            "AND success_count::bigint + failure_count <= total_images",
            name="ck_inspection_batches_counts",
        ),
        CheckConstraint(
            "status = 'processing' OR ("
            "success_count::bigint + failure_count = total_images AND ("
            "(status = 'completed' AND failure_count = 0) OR "
            "(status = 'partial_failure' AND success_count > 0 AND failure_count > 0) OR "
            "(status = 'failed' AND success_count = 0)))",
            name="ck_inspection_batches_status",
        ),
    )

    total_images: Mapped[int]
    success_count: Mapped[int]
    failure_count: Mapped[int]
    status: Mapped[str]
    errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    completed_at: Mapped[datetime | None]


class Inspection(CreatedRecord, Base):
    __tablename__ = "inspections"
    __table_args__ = (
        UniqueConstraint("storage_key", name="uq_inspections_storage_key"),
        UniqueConstraint("batch_id", "input_index", name="uq_inspections_batch_input"),
        CheckConstraint(
            "(batch_id IS NULL AND input_index IS NULL) OR "
            "(batch_id IS NOT NULL AND input_index IS NOT NULL AND input_index >= 0)",
            name="ck_inspections_batch_input",
        ),
        CheckConstraint(
            "defect_score BETWEEN 0 AND 1 AND threshold BETWEEN 0 AND 1 "
            "AND predicted_class = CASE WHEN defect_score >= threshold THEN 1 ELSE 0 END",
            name="ck_inspections_prediction",
        ),
        CheckConstraint(
            "inference_time_ms >= 0 AND inference_time_ms < 'Infinity'::double precision",
            name="ck_inspections_inference_time",
        ),
        CheckConstraint("width > 0 AND height > 0 AND size_bytes >= 0", name="ck_inspections_image"),
        Index("ix_inspections_created_at_id", "created_at", "id"),
        Index("ix_inspections_model_created_at", "model_id", "created_at", "id"),
        Index("ix_inspections_class_created_at", "predicted_class", "created_at", "id"),
    )

    batch_id: Mapped[UUID | None] = mapped_column(ForeignKey("inspection_batches.id"))
    model_id: Mapped[UUID] = mapped_column(ForeignKey("model_versions.id", ondelete="RESTRICT"))
    input_index: Mapped[int | None]
    filename: Mapped[str]
    storage_key: Mapped[str]
    media_type: Mapped[str]
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    width: Mapped[int]
    height: Mapped[int]
    predicted_class: Mapped[int] = mapped_column(SmallInteger)
    defect_score: Mapped[float] = mapped_column(Double)
    threshold: Mapped[float] = mapped_column(Double)
    inference_time_ms: Mapped[float] = mapped_column(Double)
    heatmap_key: Mapped[str | None]
    explanation_version: Mapped[str | None]


class InspectionFeedback(CreatedRecord, Base):
    __tablename__ = "inspection_feedback"
    __table_args__ = (
        CheckConstraint(
            "(status = 'confirmed_defective' AND actual_class IS NOT DISTINCT FROM 1) OR "
            "(status = 'confirmed_non_defective' AND actual_class IS NOT DISTINCT FROM 0) OR "
            "(status = 'uncertain' AND actual_class IS NULL)",
            name="ck_inspection_feedback_class",
        ),
        Index("ix_inspection_feedback_inspection_created_at", "inspection_id", "created_at", "id"),
    )

    inspection_id: Mapped[UUID] = mapped_column(ForeignKey("inspections.id"))
    status: Mapped[str]
    actual_class: Mapped[int | None] = mapped_column(SmallInteger)
    notes: Mapped[str | None]


class Report(CreatedRecord, Base):
    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("storage_key", name="uq_reports_storage_key"),
        CheckConstraint("row_count >= 0", name="ck_reports_row_count"),
        Index("ix_reports_model_id", "model_id"),
    )

    model_id: Mapped[UUID | None] = mapped_column(ForeignKey("model_versions.id", ondelete="RESTRICT"))
    format: Mapped[str]
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    row_count: Mapped[int]
    storage_key: Mapped[str]


class DriftReport(CreatedRecord, Base):
    __tablename__ = "drift_reports"
    __table_args__ = (
        CheckConstraint("sample_count >= 0 AND window_start < window_end", name="ck_drift_reports_window"),
        Index("ix_drift_reports_model_id", "model_id"),
    )

    model_id: Mapped[UUID] = mapped_column(ForeignKey("model_versions.id", ondelete="RESTRICT"))
    reference_id: Mapped[str]
    window_start: Mapped[datetime]
    window_end: Mapped[datetime]
    sample_count: Mapped[int]
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str]
