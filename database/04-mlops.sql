-- Additive and repeatable; also run explicitly on existing database volumes.
ALTER TABLE transaction_predictions ADD COLUMN IF NOT EXISTS mlflow_run_id VARCHAR(64);
ALTER TABLE transaction_predictions ADD COLUMN IF NOT EXISTS registered_model_version VARCHAR(32);
ALTER TABLE transaction_predictions ADD COLUMN IF NOT EXISTS bento_tag TEXT;
ALTER TABLE transaction_predictions ADD COLUMN IF NOT EXISTS release_id VARCHAR(100);
CREATE INDEX IF NOT EXISTS idx_prediction_release ON transaction_predictions(release_id);
