# MLflow, MinIO and BentoML deployment runbook

## Scope and status

The implementation provides a production-oriented model lifecycle: authenticated
tracking, an S3 artifact store, explicit release versions, immutable serving images,
input validation, lineage, smoke checks and rollback. It does **not** turn the entire
existing commerce/Kafka Compose environment into a production platform.

Local verification on 2026-10-01 used Python 3.13 and preinstalled numerical/API
libraries. Docker access and dependency downloads were declined. The Python 3.11
container build, MLflow authentication/S3 round trip and Bento packaging must pass
the `MLOps lifecycle` CI workflow before this change is deployed. Do not interpret
the presence of configuration or CI files as evidence those checks passed.

MinIO Community's repository was archived on 2026-04-25 and is no longer maintained:
https://github.com/minio/minio. The pinned historical image in Compose is for local
evaluation. For production, use a maintained MinIO distribution or supported S3
storage, configure its endpoint/TLS credentials and verify compatibility. The current
single-node MinIO/PostgreSQL layout has persistent storage but is not highly available.

## Data and service boundaries

- PostgreSQL `mlflow`: tracking and registry metadata.
- PostgreSQL `mlflow_auth`: separate authentication schema/migration history.
- MinIO bucket `mlflow-artifacts`: versioned, private artifacts, accessed by MLflow
  with a bucket-scoped identity. Root credentials are only mounted in storage/init.
- Trainers and packager authenticate to MLflow; they have no MinIO credentials.
- MLflow `trainer` can edit the two experiments and model registries. `releaser`
  can read experiments and edit registry entries for promotion. These are MLflow's
  coarse resource permissions, not enforcement of a separate human approval step.
  Use separate staging/production registries and protected CI environments when
  requiring segregation of duties. Only accept trusted model artifacts: sklearn
  and Bento archives use executable Python serialization.
- Bento image contains the model, code, manifest and dependencies. It runs as
  UID 10001 with a read-only filesystem, without tracking/storage credentials.
- `/predict` preserves the consumer contract. `/health` and `/ready` expose actual
  lineage. `/metrics` is Bento telemetry; `/model-metrics` contains business metrics.
- Payment features use UTC, Monday=0, with contract `payment-risk-v2-utc-monday0`.
  New records are normalized to UTC before writing legacy TIMESTAMP columns.
  Audit old non-UTC records before training; the migration does not guess their timezone.
- `reason_codes` describe business rules, not SHAP or causal model explanations.
- Payment scoring remains downstream of checkout/Kafka. It does not block payment.

## First infrastructure setup

Run from the repository root using Docker Compose >=2.24.4:

```powershell
python scripts/init_mlops_secrets.py
New-Item -ItemType Directory -Force releases | Out-Null
docker compose config --quiet
docker compose up -d --build
```

Secret generation is idempotent and prints no values. `.secrets/` and `releases/`
are ignored by Git and Docker build context. On Linux the secret directory is 0700;
files are 0644 so UID 10001 can read Compose's bind-mounted secrets. Use host ACLs on
Windows. Production should mount secrets from a secret manager. Changing a secret
file is not sufficient to rotate an initialized PostgreSQL password: rotate the
database role first and coordinate service restart. Rerunning `mlflow-init` rotates
trainer/releaser account passwords; rotate the initial MLflow administrator through
the authenticated user API instead of assuming its bootstrap config resets it.

MLflow UI: http://localhost:5000, user `mlflow-admin`, password in
`.secrets/mlflow_admin_password`. MinIO console: http://localhost:9001, credentials
in the two `minio_root_*` files. Both bind to loopback. Remote access requires an
authenticated TLS reverse proxy/tunnel; Basic authentication must not cross public
networks as plaintext. Configure `MLFLOW_ALLOWED_HOSTS` to the actual hostnames.

The additive migration `database/04-mlops.sql` runs through `mlops-db-migrate` before
the consumer starts, including existing database volumes. Do not use `down -v` to
migrate existing data. `mlflow_data` remains declared only to preserve the old volume.

## Migrating existing MLflow 2.17 data

This deployment starts a **new** PostgreSQL registry and new `*-v2` experiments.
It does not transfer SQLite history or rewrite existing artifact URIs. Preserve a
consistent backup of the old `mlflow_data` volume before the first transition, and
keep it for read-only historical access on a separate port. Export/import historical
runs through a reviewed migration process if needed; do not copy SQLite files into
PostgreSQL. Retrain payment models against the corrected feature schema. For future
MLflow upgrades, back up both databases and object storage, stop writers, test schema
migrations in staging, then run the pinned migration command:

```powershell
docker compose run --rm --no-deps mlflow python -m infra.mlflow.server --migrate
```

That command upgrades tracking metadata. Authentication migrations belong to the
auth application and must also be validated during the staging upgrade.

## Train and select a payment model

Set `SOURCE_REVISION` to the reviewed Git commit or source archive SHA256. The current
workspace need not be a Git checkout, so no commit is fabricated automatically.

```powershell
$env:SOURCE_REVISION = "<reviewed-commit-or-source-sha256>"
docker compose --profile training run --rm mlops-trainer
```

The trainer reads completed outcomes, computes the same features as the consumer,
and uses a chronological holdout with no timestamp overlap. Both partitions need
both classes; more data is required when this condition fails. The holdout is not
used to fit the released estimator. Metrics and rejected artifacts remain available
for diagnosis; rejected runs cannot be packaged. Recall >=0.40 and ROC-AUC >=0.55
are inherited demo thresholds, **not** business acceptance criteria. Set stricter,
reviewed values in Compose for the real workload and evaluate calibration/imbalance.

Inspect the run and choose its numeric registry version, for example version 3:

```powershell
docker compose --profile release run --rm model-packager python -m mlops.package_model --version 3 --output /releases
```

On Linux set `MLOPS_UID`/`MLOPS_GID` to the owner of `releases/`. Packaging must run
under Python 3.11, matching the image. It resolves the exact registry version, checks
successful-run/gate/schema lineage, verifies probability parity, saves a Bento model,
builds a Bento archive and emits a dependency lock plus a Docker build context under
`releases/v3-<id>/`. Source files and models are bundled; there is no mutable
`models:...@champion` lookup during serving. Retain the release directory and image.

Build and test the candidate, replacing the example path with the emitted one:

```powershell
docker build -t payment-risk:v3-<id> releases/v3-<id>
python -c "from pathlib import Path; from scripts.deploy_model import deploy; deploy(Path('releases/v3-<id>').resolve(), 'payment-risk:v3-<id>')"
```

The candidate runs with `--network none`; Docker exec runs smoke checks inside it.
Checks verify readiness, numeric probabilities, decision threshold and lineage.
This proves that this candidate can serve without MLflow/MinIO when the test passes.
No serving container is changed by this preflight command.

## First release, subsequent deploys and rollback

The deploy script manages one local Compose project and uses a local deployment lock.
It refuses to overwrite an unmanaged existing model-service because it cannot safely
reconstruct that container's rollback configuration.

For the **first** migration, schedule downtime, pass candidate preflight above, save
the existing model-service image/config/artifacts, and remove only its old container:

```powershell
docker compose stop consumer model-service
docker compose rm -f model-service
python scripts/deploy_model.py --release releases/v3-<id> --image payment-risk:v3-<id>
```

After successful deployment, set `MODEL_SERVICE_IMAGE` in your deployment environment
to the exact image ID printed by the script (or pushed registry digest on other hosts).
Resume consumer and always use the production overlay for subsequent stack operations:

```powershell
docker compose -f docker-compose.yml -f docker-compose.production.yml up -d --no-build consumer
```

The very first release has no managed previous version. Restore the saved original
configuration manually if it fails. Subsequent deployment commands perform isolated
preflight, check live image against recorded state, switch the serving image, run
smoke checks and automatically restore the preceding image if verification fails.
The controller stops a running consumer during the switch and resumes it after a
verified deployment or restoration, keeping new events in Kafka during the outage.
This pause addresses deployment downtime; it does not add a general inference retry
queue for unrelated model outages.
Compose recreations cause brief downtime; this is not a zero-downtime rollout. Use
a load balancer and an orchestrator for multiple replicas/rolling deployment.

To roll back a managed release:

```powershell
python scripts/deploy_model.py --rollback
```

Update persistent `MODEL_SERVICE_IMAGE` after each successful deployment/rollback.
The script stores local image IDs; cross-host delivery requires pushing to your
registry, resolving the digest and retaining it in your release records. Signing,
SBOM generation and vulnerability scans belong in the organization's release CI;
do not promote until those checks pass. No images are pushed by these scripts.

`deployment.json` records active/previous versions. An interrupted or failed operation
leaves `pending.json`; verify the actual image and `/health`, restore the recorded
active image when needed, then reconcile/remove only that pending marker. A process
killed while holding `deployment.lock` requires operator inspection before removing
the stale lock. Do not run multiple release controllers against this same project.

Only after deployment succeeds, update the registry alias from the host with release
credentials (the packager container cannot reach the host's loopback URL by default):

```powershell
$env:MLFLOW_TRACKING_URI = "http://localhost:5000"
$env:MLFLOW_TRACKING_USERNAME = "releaser"
$env:MLFLOW_TRACKING_PASSWORD_FILE = "$PWD/.secrets/mlflow_release_password"
python -m mlops.promote --release releases/v3-<id> --url http://localhost:8000
```

This command requires the pinned MLflow client dependencies. Alias promotion is
registry metadata only; changing it never swaps the running image. After rollback,
promote the restored release to reconcile the alias.

## Demand forecasting

Forecast serving remains a batch workload; the Seller API still reads PostgreSQL.
Training evaluates a recursive 30-day holdout against the existing seasonal baseline,
excludes today's partial sales, and publishes no forecasts. Zero-demand holdout or
insufficient history is rejected instead of reporting artificial zero-error metrics.

```powershell
docker compose --profile training run --rm demand-forecast-trainer
docker compose --profile training run --rm demand-forecast-trainer python -m mlops.batch_forecast --version 2
```

The batch loads an explicit gated version, serializes concurrent publications with a
PostgreSQL advisory lock, and atomically upserts 7/14/30-day results. The existing
Seller API remains compatible. Run it daily through your scheduler after the source
data closes; scheduling is not installed automatically. The uncertainty bounds are
heuristic operational bounds, not calibrated prediction intervals.

## Verification and operations

```powershell
python -m unittest discover -s tests -p test_mlops_unit.py -v
python -m pytest -q
docker compose config --quiet
```

The dedicated CI workflow exercises authenticated artifact round trips, gated training,
registry packaging, a dependency-locked image build and network-isolated inference.
Its dataset is synthetic, so it does not establish real predictive quality. Production
acceptance additionally needs representative data, load tests against the 2-second
consumer timeout, feature drift/label monitoring and restore drills.

Prometheus keeps existing business metric names and adds a separate scrape for
`/model-metrics`, plus alerts for active heuristic fallback and inference failures.
Back up both MLflow databases, the commerce database, versioned object storage and
released images/manifests. Bucket versioning is not an off-site backup. Test restoration
as one coherent snapshot. Kafka security/HA, commerce credentials, public TLS and
the existing consumer's retry/dead-letter behavior remain separate platform work.
