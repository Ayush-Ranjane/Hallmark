"""create inspection schema

Revision ID: 0001
Revises: 
Create Date: 2026-12-15 10:55:03.872308
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '0001'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'inspection_batches',
        sa.Column('total_images', sa.Integer(), nullable=False),
        sa.Column('success_count', sa.Integer(), nullable=False),
        sa.Column('failure_count', sa.Integer(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('errors', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status = 'processing' OR (success_count::bigint + failure_count = total_images AND ((status = 'completed' AND failure_count = 0) OR (status = 'partial_failure' AND success_count > 0 AND failure_count > 0) OR (status = 'failed' AND success_count = 0)))", name='ck_inspection_batches_status'),
        sa.CheckConstraint('total_images >= 0 AND success_count >= 0 AND failure_count >= 0 AND success_count::bigint + failure_count <= total_images', name='ck_inspection_batches_counts'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'model_versions',
        sa.Column('version', sa.Text(), nullable=False),
        sa.Column('architecture', sa.Text(), nullable=False),
        sa.Column('threshold', sa.Double(), nullable=False),
        sa.Column('artifact_uri', sa.Text(), nullable=False),
        sa.Column('artifact_sha256', sa.Text(), nullable=False),
        sa.Column('config', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('threshold BETWEEN 0 AND 1', name='ck_model_versions_threshold'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('version', name='uq_model_versions_version'),
    )
    op.create_table(
        'drift_reports',
        sa.Column('model_id', sa.Uuid(), nullable=False),
        sa.Column('reference_id', sa.Text(), nullable=False),
        sa.Column('window_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('window_end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('sample_count', sa.Integer(), nullable=False),
        sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('sample_count >= 0 AND window_start < window_end', name='ck_drift_reports_window'),
        sa.ForeignKeyConstraint(['model_id'], ['model_versions.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_drift_reports_model_id', 'drift_reports', ['model_id'], unique=False)
    op.create_table(
        'inspections',
        sa.Column('batch_id', sa.Uuid(), nullable=True),
        sa.Column('model_id', sa.Uuid(), nullable=False),
        sa.Column('input_index', sa.Integer(), nullable=True),
        sa.Column('filename', sa.Text(), nullable=False),
        sa.Column('storage_key', sa.Text(), nullable=False),
        sa.Column('media_type', sa.Text(), nullable=False),
        sa.Column('size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False),
        sa.Column('predicted_class', sa.SmallInteger(), nullable=False),
        sa.Column('defect_score', sa.Double(), nullable=False),
        sa.Column('threshold', sa.Double(), nullable=False),
        sa.Column('inference_time_ms', sa.Double(), nullable=False),
        sa.Column('heatmap_key', sa.Text(), nullable=True),
        sa.Column('explanation_version', sa.Text(), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("inference_time_ms >= 0 AND inference_time_ms < 'Infinity'::double precision", name='ck_inspections_inference_time'),
        sa.CheckConstraint('(batch_id IS NULL AND input_index IS NULL) OR (batch_id IS NOT NULL AND input_index IS NOT NULL AND input_index >= 0)', name='ck_inspections_batch_input'),
        sa.CheckConstraint('defect_score BETWEEN 0 AND 1 AND threshold BETWEEN 0 AND 1 AND predicted_class = CASE WHEN defect_score >= threshold THEN 1 ELSE 0 END', name='ck_inspections_prediction'),
        sa.CheckConstraint('width > 0 AND height > 0 AND size_bytes >= 0', name='ck_inspections_image'),
        sa.ForeignKeyConstraint(['batch_id'], ['inspection_batches.id'], ),
        sa.ForeignKeyConstraint(['model_id'], ['model_versions.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('batch_id', 'input_index', name='uq_inspections_batch_input'),
        sa.UniqueConstraint('storage_key', name='uq_inspections_storage_key'),
    )
    op.create_index('ix_inspections_class_created_at', 'inspections', ['predicted_class', 'created_at', 'id'], unique=False)
    op.create_index('ix_inspections_created_at_id', 'inspections', ['created_at', 'id'], unique=False)
    op.create_index('ix_inspections_model_created_at', 'inspections', ['model_id', 'created_at', 'id'], unique=False)
    op.create_table(
        'model_metrics',
        sa.Column('model_id', sa.Uuid(), nullable=False),
        sa.Column('dataset_split', sa.Text(), nullable=False),
        sa.Column('sample_count', sa.Integer(), nullable=False),
        sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('evaluated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('source', sa.Text(), nullable=False),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('sample_count >= 0', name='ck_model_metrics_sample_count'),
        sa.ForeignKeyConstraint(['model_id'], ['model_versions.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_model_metrics_model_id', 'model_metrics', ['model_id'], unique=False)
    op.create_table(
        'reports',
        sa.Column('model_id', sa.Uuid(), nullable=True),
        sa.Column('format', sa.Text(), nullable=False),
        sa.Column('filters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('row_count', sa.Integer(), nullable=False),
        sa.Column('storage_key', sa.Text(), nullable=False),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('row_count >= 0', name='ck_reports_row_count'),
        sa.ForeignKeyConstraint(['model_id'], ['model_versions.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('storage_key', name='uq_reports_storage_key'),
    )
    op.create_index('ix_reports_model_id', 'reports', ['model_id'], unique=False)
    op.create_table(
        'inspection_feedback',
        sa.Column('inspection_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('actual_class', sa.SmallInteger(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(status = 'confirmed_defective' AND actual_class IS NOT DISTINCT FROM 1) OR (status = 'confirmed_non_defective' AND actual_class IS NOT DISTINCT FROM 0) OR (status = 'uncertain' AND actual_class IS NULL)", name='ck_inspection_feedback_class'),
        sa.ForeignKeyConstraint(['inspection_id'], ['inspections.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_inspection_feedback_inspection_created_at', 'inspection_feedback', ['inspection_id', 'created_at', 'id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_inspection_feedback_inspection_created_at', table_name='inspection_feedback')
    op.drop_table('inspection_feedback')
    op.drop_index('ix_reports_model_id', table_name='reports')
    op.drop_table('reports')
    op.drop_index('ix_model_metrics_model_id', table_name='model_metrics')
    op.drop_table('model_metrics')
    op.drop_index('ix_inspections_model_created_at', table_name='inspections')
    op.drop_index('ix_inspections_created_at_id', table_name='inspections')
    op.drop_index('ix_inspections_class_created_at', table_name='inspections')
    op.drop_table('inspections')
    op.drop_index('ix_drift_reports_model_id', table_name='drift_reports')
    op.drop_table('drift_reports')
    op.drop_table('model_versions')
    op.drop_table('inspection_batches')
