-- Run as steel_migrator against the local steel_ai database after upgrading.
BEGIN;

GRANT SELECT ON model_versions, model_metrics, drift_reports TO steel_user;
GRANT SELECT, INSERT ON inspection_batches, inspections, inspection_feedback, reports TO steel_user;
GRANT UPDATE (success_count, failure_count, status, errors, completed_at)
    ON inspection_batches TO steel_user;
GRANT UPDATE (heatmap_key, explanation_version) ON inspections TO steel_user;

COMMIT;
