import argparse
import json
import math
from pathlib import Path
import time
import urllib.request


def request_json(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def verify(url, release_directory, *, timeout=60):
    directory = Path(release_directory)
    manifest = json.loads((directory / "release.json").read_text(encoding="utf-8"))
    cases = json.loads((directory / "smoke_cases.json").read_text(encoding="utf-8"))
    deadline = time.monotonic() + timeout
    while True:
        try:
            health = request_json(url.rstrip("/") + "/ready")
            if health["status"] != "ok" or health["release_id"] != manifest["release_id"]:
                raise ValueError("Unexpected model release or fallback mode")
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)
    if not cases["records"]:
        raise ValueError("Empty smoke suite")
    for i, (record, expected) in enumerate(zip(cases["records"], cases["probabilities"], strict=True)):
        response = request_json(url.rstrip("/") + "/predict", {"event_id": f"smoke-{i}", "features": record})
        if response["event_id"] != f"smoke-{i}" or response["release_id"] != manifest["release_id"]:
            raise ValueError("Response lineage mismatch")
        if not math.isclose(response["risk_score"], expected, rel_tol=1e-6, abs_tol=1e-6):
            raise ValueError("Serving probability differs from training")
        prediction = "payment_failure_likely" if expected >= manifest["decision_threshold"] else "payment_failure_unlikely"
        if response["prediction"] != prediction or response["model_version"] != str(manifest["registered_model_version"]):
            raise ValueError("Wrong threshold or registry version")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--release", required=True)
    args = parser.parse_args()
    result = verify(args.url, args.release)
    print(f"Smoke checks passed for {result['release_id']}")
