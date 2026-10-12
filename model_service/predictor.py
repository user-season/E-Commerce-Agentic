import math

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator

from model_service.risk import _risk_level, explain_risk, score_payment_failure
from shared.features import FEATURES, FEATURE_SCHEMA_VERSION
from shared.release import validate_release


class RiskFeatures(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    quantity: int = Field(gt=0, le=1_000_000)
    unit_price: float = Field(gt=0)
    total_amount: float = Field(gt=0)
    event_hour: int = Field(ge=0, le=23)
    event_weekday: int = Field(ge=0, le=6)
    category: str = Field(min_length=1, max_length=100)
    payment_method: str = Field(min_length=1, max_length=50)
    province: str = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def consistent_amount(self):
        if not math.isclose(self.quantity * self.unit_price, self.total_amount, rel_tol=1e-9, abs_tol=0.01):
            raise ValueError("total_amount must equal quantity * unit_price")
        return self

    def inference_features(self) -> dict:
        # Derive explanation flags; callers cannot contradict actual inputs.
        return {
            **self.model_dump(),
            "is_e_wallet": self.payment_method == "e_wallet",
            "is_cod": self.payment_method == "cod",
            "is_weekend": self.event_weekday >= 5,
            "is_night_time": self.event_hour < 6 or self.event_hour >= 22,
        }


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=100)
    features: RiskFeatures


class Predictor:
    def __init__(self, model=None, manifest=None, *, allow_fallback=False):
        self.model = model
        if model is None:
            if not allow_fallback:
                raise RuntimeError("A packaged model is required; heuristic fallback is disabled")
            self.manifest = {
                "model_name": "payment_failure_risk_heuristic", "model_version": "2.0.0",
                "model_type": "heuristic", "decision_threshold": 0.5,
                "feature_schema_version": FEATURE_SCHEMA_VERSION,
            }
            self.positive_index = None
        else:
            validate_release(manifest)
            self.manifest = {**manifest, "model_type": "sklearn", "model_version": str(manifest["registered_model_version"])}
            classes = list(model.classes_)
            if set(classes) != {0, 1}:
                raise ValueError("Expected binary classes 0=success, 1=failed")
            self.positive_index = classes.index(1)
            if list(model.feature_names_in_) != FEATURES:
                raise ValueError("Model input columns differ from the serving contract")

    def health(self):
        return {
            "status": "degraded" if self.model is None else "ok",
            **{key: self.manifest.get(key) for key in (
                "model_name", "model_version", "model_type", "mlflow_run_id",
                "registered_model_version", "bento_model_tag", "release_id", "feature_schema_version",
            )},
        }

    def predict(self, request: PredictionRequest) -> dict:
        features = request.features.inference_features()
        if self.model is None:
            score = score_payment_failure(features)
        else:
            frame = pd.DataFrame([{key: features[key] for key in FEATURES}], columns=FEATURES)
            score = float(self.model.predict_proba(frame)[0, self.positive_index])
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise RuntimeError("Model returned an invalid probability")
        return {
            "event_id": request.event_id,
            "model_name": self.manifest["model_name"],
            "model_version": self.manifest["model_version"],
            "prediction": "payment_failure_likely" if score >= self.manifest["decision_threshold"] else "payment_failure_unlikely",
            "risk_score": round(score, 6), "risk_level": _risk_level(score),
            "reason_codes": explain_risk(features),
            "explanation_type": "business_rules",
            "mlflow_run_id": self.manifest.get("mlflow_run_id"),
            "registered_model_version": self.manifest.get("registered_model_version"),
            "bento_tag": self.manifest.get("bento_model_tag"),
            "release_id": self.manifest.get("release_id"),
        }
