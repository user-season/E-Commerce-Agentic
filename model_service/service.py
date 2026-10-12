import json
import os
from pathlib import Path

import bentoml
import bentoml.sklearn

from model_service.api import create_app
from model_service.predictor import Predictor

app = create_app(lambda: bentoml.get_current_service().predictor)


@bentoml.service(workers=1, resources={"cpu": "1"}, traffic={"timeout": 5, "max_concurrency": 32})
@bentoml.asgi_app(app, path="/")
class PaymentRiskService:
    def __init__(self):
        manifest_path = Path(__file__).resolve().parents[1] / "release.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            model = bentoml.sklearn.load_model(manifest["bento_model_tag"])
            self.predictor = Predictor(model, manifest)
        else:
            allow = os.getenv("ALLOW_HEURISTIC_FALLBACK", "false").lower() == "true"
            if os.getenv("APP_ENV", "production") == "production":
                allow = False
            self.predictor = Predictor(allow_fallback=allow)
