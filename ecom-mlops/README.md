# E-commerce recommendation service

Standalone Python service for product recommendations. All implementation lives in
`ecom-mlops`; no backend/frontend migrations or root Compose changes are required.
The backend integration is intentionally **not** implemented here.

## Architecture

- `domain.py`: immutable product, interaction and ranking records, ranking interface.
- `model.py`: sparse TF-IDF character-ngram content model and decayed popularity.
- `evaluation.py`: temporal warm-user holdout evaluation against popularity.
- `ports.py`, `pipeline.py`: model repository/tracker interfaces and train/promote use cases.
- `serialization.py`: canonical snapshot encoding and SHA-256 provenance.
- `infrastructure/`: JSON snapshots, PostgreSQL extraction, model bundles and MLflow adapter.
- `api.py`, `settings.py`, `cli.py`: HTTP and command-line composition/configuration.

The application workflow depends on interfaces rather than PostgreSQL or MLflow.
No imports from the backend package; Python dependencies are separate. Model training
is offline. API workers load one immutable version during lifespan startup.

## Setup (PowerShell, from repository root)

```powershell
python -m venv ecom-mlops/.venv
& ecom-mlops/.venv/Scripts/python.exe -m pip install -e './ecom-mlops[dev]'
# Optional: full experiment tracking, including local SQLite storage
& ecom-mlops/.venv/Scripts/python.exe -m pip install -e './ecom-mlops[tracking]'
$env:RECOMMENDER_API_KEY = (& ecom-mlops/.venv/Scripts/python.exe -c 'import secrets; print(secrets.token_urlsafe(32))')
$env:RECOMMENDER_ARTIFACT_DIR = 'ecom-mlops/artifacts'
```

See `.env.example` for variables. The application reads process environment;
it does not automatically load `.env`. Never commit credentials, snapshots or artifacts.
Use TLS/service-network isolation outside localhost. Only trusted backend services
should receive the bearer key; this is not an end-user JWT endpoint.

## Extract existing commerce data

Provide a **SELECT-only PostgreSQL role** with access to catalog, inventory, shops,
orders, order status histories and wishlists. No DDL/DML, role creation or migration
is performed by this service. Database access is only needed by extraction, not serving.

```powershell
$env:RECOMMENDER_DATABASE_URL = 'postgresql+psycopg://readonly:YOUR_PASSWORD@localhost:5432/ecommerce_db'
& ecom-mlops/.venv/Scripts/ecom-mlops.exe extract --output ecom-mlops/data/snapshot-001.json
```

Extraction uses a read-only repeatable-read transaction and 30-second statement timeout.
It selects approved products in active categories and active non-vacation shops with at
least one active, in-stock variant. Purchases come only from DELIVERED shop orders;
wishlists provide a weaker signal. It does not read emails, addresses or payment data.
User UUIDs still constitute behavioral identifiers: restrict access, define retention,
and rebuild/purge snapshots and artifacts when honoring deletion requests.

Delivery timestamp uses the first DELIVERED status-history entry, falling back to
shop-order `updated_at` for legacy records. This fallback is not an exact delivery time.
Products not eligible at snapshot capture and future-dated events are excluded.
The current schema has no click/view event history; this service does not add it.

You can also supply your own validated JSON dataset with this structure:

```json
{
  "captured_at": "2026-11-07T00:00:00+00:00",
  "products": [
    {"product_id": "00000000-0000-0000-0000-000000000001", "name": "Bàn phím cơ", "category": "Máy tính", "brand": "", "description": "Bàn phím chơi game"},
    {"product_id": "00000000-0000-0000-0000-000000000002", "name": "Bàn phím không dây", "category": "Máy tính", "brand": "", "description": "Bàn phím văn phòng"}
  ],
  "interactions": []
}
```

This is synthetic example data, not real records. Replace timestamps for expiry testing.
All IDs must be UUID strings and event timestamps timezone-aware and <= capture time.
An interaction has `user_id`, `product_id`, `occurred_at` and positive `weight`.

## Train, evaluate and deploy

```powershell
# Optional: an existing MLflow server, or a local SQLite URI with [tracking] installed
# $env:MLFLOW_TRACKING_URI = 'http://127.0.0.1:5000'
& ecom-mlops/.venv/Scripts/ecom-mlops.exe train --dataset ecom-mlops/data/snapshot-001.json --version content-v1
& ecom-mlops/.venv/Scripts/ecom-mlops.exe promote --version content-v1
& ecom-mlops/.venv/Scripts/ecom-mlops.exe serve --port 8001
```

Training writes an immutable bundle: `features.npz`, `ranking.json`, `manifest.json`.
Manifest includes source fingerprint, capture/training times, parameters and metrics.
Bundles contain no pickle or executable model deserialization. Checksums detect
accidental corruption, not malicious replacement; storage must remain trusted.
MLflow optionally logs metrics, tags and the complete bundle under a run's `model/`
artifact path. **The local version store is the deployment registry**, not MLflow
Model Registry. Serving has no runtime dependency on the tracking server.

Evaluation splits interactions at a global temporal boundary (~80/20), fits histories
and popularity using only earlier events, and measures warm-user novel-item Recall@K,
NDCG@K and coverage against a popularity baseline. The product catalog/text are from
the current snapshot, not historical availability: this is a constrained offline proxy,
not evidence of causal/online lift. No metrics are fabricated for insufficient data.

Promotion requires >=5 evaluated users, positive NDCG, and NDCG no worse than popularity.
For a demo with sparse/no interactions only, explicitly bypass that gate:

```powershell
& ecom-mlops/.venv/Scripts/ecom-mlops.exe promote --version content-v1 --allow-unvalidated
```

Promotion atomically updates `champion.json`. Restart all API workers to activate it.
Rollback uses the same promote command with an older version (or pins
`RECOMMENDER_MODEL_VERSION` at deployment). Never mutate an existing version directory.
If MLflow logging fails, the local candidate remains saved but is **not** promoted;
use a new version on retry. Retraining/scheduling is an external job: run extract,
train, validate, promote and rollout in that order. No background scheduler is started
inside API workers, and no unattended production promotion is enabled.

## API contract

OpenAPI is generated from the implementation at `/openapi.json`; interactive docs
are at `/docs`. Health probes do not require a key; ranking endpoints require
`Authorization: Bearer <RECOMMENDER_API_KEY>`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/ready` | 200 only when a valid, fresh model is loaded; otherwise 503 |
| POST | `/v1/recommendations` | User-content ranking or anonymous/new-user popularity |
| GET | `/v1/products/{product_id}/similar?limit=20` | Content similarity; 404 for absent seed |

Example request (limit 1..100, at most 500 exclusions):

```json
{"user_id": null, "placement": "home", "limit": 12, "exclude_product_ids": []}
```

`placement` is a validated context label for compatibility; v1 does not apply
placement-specific ranking. Known users get recommendations from a weighted content
profile; previously interacted products are excluded. Unknown users get popularity.
With no interactions, popularity ties fall back to deterministic product-ID order.
All eligible products may be returned up to the requested limit; fewer results or
an empty list is valid when exclusions exhaust the catalog. Scores are relative
ranking values, **not probabilities** and not comparable across strategies.

Response shape:

```json
{
  "request_id": "00000000-0000-0000-0000-000000000099",
  "model_version": "content-v1",
  "strategy": "popularity",
  "items": [{"product_id": "00000000-0000-0000-0000-000000000001", "score": 0.7}]
}
```

Model data are a snapshot: the future backend caller MUST recheck current visibility,
shop status and inventory, hydrate product details in a batch preserving rank, and
fallback on timeout/503. Model age is limited by `RECOMMENDER_MAX_MODEL_AGE_HOURS`
(default 168); expired snapshots return 503. New products/interactions need a new
snapshot/train/deploy cycle. No database queries occur on the inference path.

## Docker (standalone)

```powershell
docker build -t ecom-recommender ./ecom-mlops
docker run --rm -p 127.0.0.1:8001:8001 --env RECOMMENDER_API_KEY --mount "type=bind,source=$((Resolve-Path ecom-mlops/artifacts).Path),target=/models,readonly" ecom-recommender
```

Container runs as a non-root user; mount readable artifacts. The image is serving-only
without optional MLflow dependencies. No root Compose edits are included.

## Tests and operations

```powershell
& ecom-mlops/.venv/Scripts/python.exe -m pytest ecom-mlops/tests -q
& ecom-mlops/.venv/Scripts/python.exe -m ruff check ecom-mlops/src ecom-mlops/tests
& ecom-mlops/.venv/Scripts/python.exe -m ruff format --check ecom-mlops/src ecom-mlops/tests
```

Tests cover ranking, exclusions/cold start, schema/auth/HTTP errors, snapshot validation,
artifact integrity/expiry, train/promote/rollback, temporal evaluation and read-only
SQL adapter calls. MLflow local integration is optional and skips without its full
storage dependencies. SQL tests use a fake connection: a real PostgreSQL execution
check is still required in the deployment environment.

Serving computes sparse catalog-to-profile scores (O(catalog size), no N×N dense
matrix), uses partial top-K selection and limits user profiles to 100 products.
Catalog/features/user histories must fit worker memory. Replicas can share a
read-only model bundle; use a fixed version for consistent rollouts. At larger scale,
replace retrieval with an approximate-nearest-neighbor adapter, and move profiles
out of bundles. Logs capture route templates, status and duration without request
bodies/IDs/keys; disable or sanitize proxy/Uvicorn access logs if paths are sensitive.
No load benchmark, online conversion measurement, full metrics backend or automatic
scheduling is claimed by this initial service.
