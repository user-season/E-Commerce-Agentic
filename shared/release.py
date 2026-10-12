import math

from shared.features import FEATURE_SCHEMA_VERSION


def validate_metadata(metadata: dict) -> None:
    if metadata.get("quality_gate_passed") is not True:
        raise ValueError("Only quality-gated models can be released")
    if metadata.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
        raise ValueError("Incompatible feature schema; retrain using the current contract")
    threshold = float(metadata.get("decision_threshold", -1))
    if not math.isfinite(threshold) or not 0 < threshold < 1:
        raise ValueError("decision_threshold must be finite and between 0 and 1")
    for name in ("model_name", "mlflow_run_id", "source_revision"):
        if not metadata.get(name):
            raise ValueError(f"Missing release lineage: {name}")


def validate_release(manifest: dict) -> None:
    validate_metadata(manifest)
    version = str(manifest.get("registered_model_version", ""))
    if not version.isdigit() or int(version) < 1:
        raise ValueError("Release must pin a numeric registry version")
    tag = manifest.get("bento_model_tag", "")
    if ":" not in tag or tag.endswith(":latest"):
        raise ValueError("Release must pin an immutable Bento model tag")
