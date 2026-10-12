"""Offline behavioral tests; runnable with stdlib unittest as well as pytest."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import joblib
import numpy as np
import pandas as pd
from pydantic import ValidationError
import yaml

from model_service.api import create_app
from model_service.predictor import PredictionRequest, Predictor
from shared.features import FEATURES, FEATURE_SCHEMA_VERSION, build_transaction_features
from shared.risk_training import build_pipeline, chronological_split, evaluate
from shared.demand import build_training_frame, forecast_variant, train_candidate
from shared.release import validate_release
from scripts import deploy_model

ROOT = Path(__file__).resolve().parents[1]


def sample(**overrides):
    data = {"event_time": "2026-09-28T00:30:00Z", "quantity": 2, "unit_price": 100000,
            "total_amount": 200000, "category": "electronics", "payment_method": "e_wallet", "province": "HCM"}
    data.update(overrides)
    return build_transaction_features(data)


def manifest(**overrides):
    data = {"model_name": "payment_failure_classifier", "mlflow_run_id": "run-123",
            "registered_model_version": "7", "bento_model_tag": "payment_failure_classifier:abc123",
            "source_revision": "test-source", "release_id": "v7-abc123", "decision_threshold": 0.5,
            "quality_gate_passed": True, "feature_schema_version": FEATURE_SCHEMA_VERSION}
    data.update(overrides)
    return data


class FeatureContractTests(unittest.TestCase):
    def test_equivalent_offsets_produce_identical_features(self):
        self.assertEqual(sample(), sample(event_time="2026-09-28T07:30:00+07:00"))

    def test_utc_boundary_and_monday_zero(self):
        features = sample(event_time="2026-09-28T00:30:00+07:00")
        self.assertEqual((features["event_weekday"], features["event_hour"]), (6, 17))
        self.assertTrue(features["is_weekend"])

    def test_all_weekdays_and_naive_legacy_utc(self):
        for day in range(7):
            value = datetime(2026, 9, 28) + timedelta(days=day)
            self.assertEqual(sample(event_time=value)["event_weekday"], day)
            self.assertEqual(sample(event_time=value), sample(event_time=value.replace(tzinfo=timezone.utc)))

    def test_no_outcome_leakage(self):
        self.assertEqual(sample(), sample(payment_status="failed", order_status="payment_failed"))


class ServingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records = [sample(payment_method="e_wallet" if i % 2 else "cod", quantity=1, unit_price=10000*(i+1), total_amount=10000*(i+1)) for i in range(60)]
        cls.frame = pd.DataFrame(records)[FEATURES]
        cls.model = build_pipeline().fit(cls.frame, [i % 2 for i in range(60)])

    def client(self, model=None, metadata=None):
        predictor = Predictor(self.model if model is None else model, metadata or manifest())
        return TestClient(create_app(lambda: predictor))

    def test_probability_and_lineage_match_original_pipeline(self):
        record = self.frame.iloc[1].to_dict()
        response = self.client().post("/predict", json={"event_id": "evt1", "features": record})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        expected = float(self.model.predict_proba(self.frame.iloc[[1]])[0, 1])
        self.assertAlmostEqual(body["risk_score"], expected, places=6)
        self.assertEqual(body["registered_model_version"], "7")
        self.assertEqual(body["event_id"], "evt1")
        self.assertEqual(body["explanation_type"], "business_rules")

    def test_metadata_threshold_controls_decision(self):
        record = self.frame.iloc[1].to_dict()
        score = float(self.model.predict_proba(self.frame.iloc[[1]])[0, 1])
        body = self.client(metadata=manifest(decision_threshold=(score+1)/2)).post("/predict", json={"event_id": "evt1", "features": record}).json()
        self.assertEqual(body["prediction"], "payment_failure_unlikely")

    def test_corrupt_or_missing_model_fails_closed(self):
        with self.assertRaises(RuntimeError):
            Predictor()
        for metadata in (manifest(quality_gate_passed=False), manifest(feature_schema_version="v1"), manifest(decision_threshold=float("nan")), manifest(bento_model_tag="risk:latest")):
            with self.assertRaises(ValueError):
                Predictor(self.model, metadata)

    def test_explicit_demo_fallback_is_visible(self):
        predictor = Predictor(allow_fallback=True)
        client = TestClient(create_app(lambda: predictor))
        self.assertEqual(client.get("/health").json()["status"], "degraded")
        self.assertIn("model_fallback_active 1.0", client.get("/model-metrics").text)

    def test_missing_bad_and_inconsistent_inputs_return_422(self):
        for features in ({}, {**sample(), "event_weekday": 7}, {**sample(), "quantity": -1}, {**sample(), "total_amount": 20}, {**sample(), "total_amount": "NaN"}):
            self.assertEqual(self.client().post("/predict", json={"event_id": "evt1", "features": features}).status_code, 422)

    def test_flags_cannot_override_explanations(self):
        features = sample(payment_method="cod")
        features["is_e_wallet"] = True
        result = self.client().post("/predict", json={"event_id": "evt1", "features": features}).json()
        self.assertNotIn("e_wallet_payment", result["reason_codes"])

    def test_serialization_parity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.joblib"
            joblib.dump(self.model, path)
            recovered = joblib.load(path)
            np.testing.assert_allclose(recovered.predict_proba(self.frame), self.model.predict_proba(self.frame))

    def test_inference_error_returns_503_without_fallback(self):
        with patch.object(self.model, "predict_proba", side_effect=RuntimeError("broken")):
            client = self.client()
            with self.assertLogs("model_service.api", level="ERROR"):
                response = client.post("/predict", json={"event_id": "evt1", "features": sample()})
            self.assertEqual(response.status_code, 503)
            self.assertIn("model_inference_errors_total 1.0", client.get("/model-metrics").text)

    def test_nan_probability_is_not_recorded_as_prediction(self):
        with patch.object(self.model, "predict_proba", return_value=np.array([[0.1, np.nan]])):
            client = self.client()
            with self.assertLogs("model_service.api", level="ERROR"):
                response = client.post("/predict", json={"event_id": "evt1", "features": sample()})
            self.assertEqual(response.status_code, 503)

    def test_unseen_category_supported(self):
        self.assertEqual(self.client().post("/predict", json={"event_id": "evt1", "features": sample(category="new-category")}).status_code, 200)


class TrainingTests(unittest.TestCase):
    def test_split_has_no_timestamp_overlap(self):
        frame = pd.DataFrame([{"event_id": str(i), "event_time": datetime(2026, 1, 1)+timedelta(hours=i//2), "label": i%2} for i in range(100)])
        train, test = chronological_split(frame.sample(frac=1, random_state=2))
        self.assertLess(train.event_time.max(), test.event_time.min())

    def test_single_class_holdout_is_rejected(self):
        frame = pd.DataFrame([{"event_id": str(i), "event_time": i, "label": i%2 if i < 80 else 0} for i in range(100)])
        with self.assertRaises(ValueError):
            chronological_split(frame)

    def test_forecast_baseline_is_recursive_and_nonnegative(self):
        values = forecast_variant(None, [5.0]*30, datetime(2026, 9, 30).date())
        self.assertEqual(values, [5.0]*30)

    def test_forecast_uses_closed_days(self):
        inventory = pd.DataFrame([{"variant_id": 1}])
        frame, history = build_training_frame(pd.DataFrame(), inventory)
        self.assertEqual(frame.sale_date.max().date(), datetime.now(timezone.utc).date()-timedelta(days=1))
        with self.assertRaises(ValueError):
            train_candidate(frame)

    def test_forecast_evaluates_recursive_holdout_without_refitting(self):
        inventory = pd.DataFrame([{"variant_id": 1}])
        end = pd.Timestamp(datetime.now(timezone.utc).date()-timedelta(days=1))
        sales = pd.DataFrame({"variant_id": 1, "sale_date": pd.date_range(end=end, periods=180), "units": 5.0})
        frame, _ = build_training_frame(sales, inventory)
        model, metrics = train_candidate(frame)
        self.assertEqual(metrics["mae"], 0.0)
        changed = frame.copy()
        changed.loc[changed.sale_date > end-pd.Timedelta(days=30), "units"] = 100.0
        second_model, second_metrics = train_candidate(changed)
        np.testing.assert_allclose(model.predict(frame.iloc[:10][list(model.feature_names_in_)]), second_model.predict(frame.iloc[:10][list(model.feature_names_in_)]))
        self.assertGreater(second_metrics["mae"], metrics["mae"])


class ConfigurationTests(unittest.TestCase):
    def test_compose_references_exist_and_infra_harness_matches(self):
        stack = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
        harness = yaml.safe_load((ROOT / "docker-compose.mlops.yml").read_text(encoding="utf-8"))
        for name, service in harness["services"].items():
            self.assertEqual(service, stack["services"][name], name)
        for name, service in stack["services"].items():
            for dependency in service.get("depends_on", {}):
                self.assertIn(dependency, stack["services"], name)
            for network in service.get("networks", []):
                self.assertIn(network, stack["networks"], name)
            for secret in service.get("secrets", []):
                self.assertIn(secret, stack["secrets"], name)
        self.assertNotIn("volumes", stack["services"]["model-service"])
        self.assertIn("mlops-db-migrate", stack["services"]["consumer"]["depends_on"])


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.releases = self.root / "releases"
        self.releases.mkdir()
        self.previous = {"image": "sha256:old", "release": "old-release", "release_id": "old"}
        self.candidate = {"image": "sha256:new", "release": "new-release", "release_id": "new"}
        (self.releases / "deployment.json").write_text(json.dumps({"active": self.previous, "previous": None}))

    def tearDown(self):
        self.directory.cleanup()

    def compose(self, image, *args):
        if args[0] == "ps":
            return "consumer-container" if args[-1] == "consumer" else "model-container"
        return ""

    def test_failed_live_smoke_restores_previous_and_preserves_state(self):
        with patch.object(deploy_model, "ROOT", self.root), patch.object(deploy_model, "deploy", return_value=self.candidate), patch.object(deploy_model, "docker", return_value="sha256:old"), patch.object(deploy_model, "compose", side_effect=self.compose) as compose, patch.object(deploy_model, "verify", side_effect=[RuntimeError("bad candidate"), self.previous]), patch("sys.argv", ["deploy", "--release", "unused", "--image", "new"]):
            with self.assertRaisesRegex(RuntimeError, "bad candidate"):
                deploy_model.main()
        calls = [(call.args[0], call.args[1]) for call in compose.call_args_list]
        self.assertIn(("sha256:new", "stop"), calls)
        self.assertIn(("sha256:old", "up"), calls)
        self.assertIn(("sha256:old", "start"), calls)
        self.assertEqual(json.loads((self.releases / "deployment.json").read_text())["active"], self.previous)
        self.assertTrue((self.releases / "pending.json").exists())
        self.assertFalse((self.releases / "deployment.lock").exists())

    def test_success_records_previous_and_resumes_consumer(self):
        with patch.object(deploy_model, "ROOT", self.root), patch.object(deploy_model, "deploy", return_value=self.candidate), patch.object(deploy_model, "docker", return_value="sha256:old"), patch.object(deploy_model, "compose", side_effect=self.compose) as compose, patch.object(deploy_model, "verify", return_value=self.candidate), patch("sys.argv", ["deploy", "--release", "unused", "--image", "new"]):
            deploy_model.main()
        state = json.loads((self.releases / "deployment.json").read_text())
        self.assertEqual(state, {"active": self.candidate, "previous": self.previous})
        self.assertFalse((self.releases / "pending.json").exists())
        compose.assert_any_call("sha256:new", "start", "consumer")

    def test_image_drift_prevents_switch(self):
        with patch.object(deploy_model, "ROOT", self.root), patch.object(deploy_model, "deploy", return_value=self.candidate), patch.object(deploy_model, "docker", return_value="sha256:other"), patch.object(deploy_model, "compose", side_effect=self.compose) as compose, patch("sys.argv", ["deploy", "--release", "unused", "--image", "new"]):
            with self.assertRaisesRegex(ValueError, "differs"):
                deploy_model.main()
        self.assertFalse(any(call.args[1] == "up" for call in compose.call_args_list))

    def test_pending_deployment_prevents_concurrent_action(self):
        (self.releases / "pending.json").write_text("{}")
        with patch.object(deploy_model, "ROOT", self.root), patch.object(deploy_model, "deploy") as deploy, patch("sys.argv", ["deploy", "--release", "unused", "--image", "new"]):
            with self.assertRaisesRegex(ValueError, "reconciliation"):
                deploy_model.main()
        deploy.assert_not_called()


if __name__ == "__main__":
    unittest.main()
