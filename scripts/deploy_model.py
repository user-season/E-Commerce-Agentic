"""Single-host release/rollback with isolated smoke tests and automatic restoration.

Does not push images or modify MLflow aliases. Run mlops.promote after deployment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mlops.smoke import verify


def docker(*args, env=None):
    return subprocess.run(["docker", *args], cwd=ROOT, env=env, text=True, capture_output=True, check=True).stdout.strip()


def compose(image, *args):
    environment = {**os.environ, "MODEL_SERVICE_IMAGE": image}
    return docker("compose", "-f", "docker-compose.yml", "-f", "docker-compose.production.yml", *args, env=environment)


def write_state(path, state):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(state, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def deploy(release, image):
    manifest = json.loads((release / "release.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256((release / "model.bento").read_bytes()).hexdigest()
    if digest != manifest["bento_sha256"]:
        raise ValueError("Bento archive checksum does not match release manifest")
    # Inspect and use an immutable local image ID even when input is a mutable tag.
    image_id = docker("image", "inspect", image, "--format", "{{.Id}}")
    name = "risk-smoke-" + uuid.uuid4().hex[:12]
    started = False
    try:
        docker("run", "-d", "--name", name, "--network", "none", "--read-only",
               "--tmpfs", "/tmp:mode=1777", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
               "-e", "APP_ENV=production", "-e", "ALLOW_HEURISTIC_FALLBACK=false",
               "--mount", f"type=bind,source={release},target=/checks,readonly",
               "--mount", f"type=bind,source={ROOT / 'mlops' / 'smoke.py'},target=/smoke.py,readonly", image_id)
        started = True
        docker("exec", name, "python", "/smoke.py", "--url", "http://localhost:8000", "--release", "/checks")
    finally:
        # Only this invocation's random, explicitly named smoke container is removed.
        if started:
            docker("rm", "-f", name)
    return {"image": image_id, "release": str(release), "release_id": manifest["release_id"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", type=Path)
    parser.add_argument("--image")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if not args.rollback and (not args.release or not args.image):
        parser.error("Deployment requires --release and --image")
    state_path = ROOT / "releases" / "deployment.json"
    state_path.parent.mkdir(exist_ok=True)
    lock = state_path.with_suffix(".lock")
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        pending_path = state_path.with_name("pending.json")
        if pending_path.exists():
            raise ValueError("An interrupted/failed deployment needs reconciliation; see docs/mlops-production.md")
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
        if args.rollback:
            target = state.get("previous")
            if not target:
                raise ValueError("No recorded previous release")
            candidate = deploy(Path(target["release"]), target["image"])
        else:
            candidate = deploy(args.release.resolve(), args.image)
        previous = state.get("active")
        # Refuse to overwrite drifted state: this is not a distributed deployment lock.
        container_id = compose(candidate["image"], "ps", "-q", "model-service")
        prior_image = docker("inspect", container_id, "--format", "{{.Image}}") if container_id else None
        if prior_image and not previous:
            raise ValueError("Existing model-service has no managed rollback state; follow the first-release runbook")
        if previous and prior_image != previous["image"]:
            raise ValueError("Running image differs from deployment state; reconcile before deploying")
        write_state(pending_path, {"candidate": candidate, "prior_image": prior_image})
        consumer_running = bool(compose(candidate["image"], "ps", "--status", "running", "-q", "consumer"))
        if consumer_running:
            # The legacy consumer does not retry failed HTTP predictions. Pause
            # ingestion during this single-host switch so events remain in Kafka.
            compose(candidate["image"], "stop", "consumer")
        try:
            compose(candidate["image"], "up", "-d", "--no-deps", "--no-build", "--wait", "--wait-timeout", "120", "model-service")
            verify("http://localhost:8000", candidate["release"])
        except Exception:
            if prior_image:
                compose(prior_image, "up", "-d", "--no-deps", "--no-build", "--wait", "--wait-timeout", "120", "model-service")
                if previous:
                    verify("http://localhost:8000", previous["release"])
                if consumer_running:
                    compose(prior_image, "start", "consumer")
            else:
                compose(candidate["image"], "stop", "model-service")
            raise
        write_state(state_path, {"active": candidate, "previous": previous})
        pending_path.unlink()
        if consumer_running:
            compose(candidate["image"], "start", "consumer")
        print(f"Serving {candidate['release_id']} using {candidate['image']}")
        print("Persist MODEL_SERVICE_IMAGE to this image ID/digest before subsequent full-stack compose runs.")
    finally:
        lock.unlink()


if __name__ == "__main__":
    main()
