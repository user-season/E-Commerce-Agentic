import logging
import time

from fastapi import FastAPI, HTTPException
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from starlette.responses import Response

from model_service.predictor import PredictionRequest

logger = logging.getLogger(__name__)


def create_app(get_predictor):
    app = FastAPI(title="Payment Risk Model", version="2.0.0")
    registry = CollectorRegistry()
    predictions = Counter("model_predictions_total", "Successful predictions", registry=registry)
    high_risk = Counter("model_high_risk_predictions_total", "High risk predictions", registry=registry)
    errors = Counter("model_inference_errors_total", "Inference failures", registry=registry)
    latency = Histogram("model_prediction_latency_seconds", "Inference latency", registry=registry)
    fallback = Gauge("model_fallback_active", "1 if heuristic is serving", registry=registry)

    @app.get("/health")
    def health():
        return get_predictor().health()

    @app.get("/ready")
    def ready():
        # Predictor construction fails startup for missing/corrupt production artifacts.
        return get_predictor().health()

    @app.get("/model-metrics")
    def metrics():
        fallback.set(get_predictor().model is None)
        return Response(generate_latest(registry), media_type="text/plain; version=0.0.4")

    @app.post("/predict")
    def predict(request: PredictionRequest):
        start = time.perf_counter()
        try:
            result = get_predictor().predict(request)
            predictions.inc()
            if result["risk_level"] == "high":
                high_risk.inc()
            return result
        except Exception:
            errors.inc()
            logger.exception("Prediction failed", extra={"event_id": request.event_id})
            raise HTTPException(status_code=503, detail="Model inference unavailable") from None
        finally:
            latency.observe(time.perf_counter() - start)

    return app
