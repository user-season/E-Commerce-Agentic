# Product Recommendation Service

This document describes the implemented service and operational behavior. Recommendation is a separate FastAPI service: the commerce backend exports snapshots and remains responsible for customer identity and live catalog eligibility. It does not connect directly to the commerce database. Training computes co-purchase and TF-IDF content-similarity artifacts from delivered purchases and catalog snapshots; it does not automatically activate a model.

## Run locally

From `ecom-recommendation/`:

```bash
python -m venv .venv
# Activate the virtual environment for your shell
python -m pip install -e ".[dev]"
```

Create `.env.recommendation` from `.env.example` if it does not already exist. Set a unique `API_KEY` of at least 32 characters. Local defaults use `ARTIFACT_DIR=artifacts`, SQLite metadata, local file artifacts, and in-process background training. To use the worker locally, configure a shared metadata database and set `TRAINING_EXECUTION=worker`, then run the worker in another terminal:

```bash
uvicorn app.main:app --reload --port 8001
python -m app.infrastructure.worker
```

Run lint/tests from this directory:

```bash
ruff check app tests
pytest -q
```

## Docker Compose deployment

From the repository root, configure `.env`, `ecom-recommendation/.env.recommendation`, MinIO credentials and `infra/minio/minio.license`, then run:

```bash
docker compose up -d --build --wait
```

Compose sets `STORAGE_BACKEND=minio` and `TRAINING_EXECUTION=worker`, stores Recommendation metadata in `recommendation-postgres`, artifacts in MinIO, and runs a separate `recommendation-worker`. The host port for Recommendation API is `8001`; PostgreSQL is published on `RECOMMENDATION_POSTGRES_PORT` (default `5433` in Compose, while the root `.env.example` currently uses `5434`). The PostgreSQL container listens on port `5432`; service-to-service database URLs must use that internal port. The Recommendation API itself is authenticated by `X-API-Key`; health endpoints are public.

Useful endpoints:

| Endpoint | Purpose |
|---|---|
| `/docs` | OpenAPI UI. |
| `/api/v1/health/live` | Liveness only; does not require or prove an active model. |
| `/api/v1/health/ready` | Readiness; returns not-ready when no valid active model is selected. |
| `/api/v1/datasets` | Authenticated JSON snapshot upload (`POST`), lookup (`GET /{dataset_id}`), and deletion (`DELETE /{dataset_id}`). |
| `/api/v1/datasets/staging` | Authenticated staged Parquet dataset flow: create staging (`POST /datasets/staging`), upload batches (`PUT /datasets/{id}/batches/{kind}/{index}`), and finalize (`POST /datasets/{id}/finalize`). |
| `/api/v1/training-jobs` | Authenticated training job submission/status. |
| `/api/v1/models` | Authenticated model registry (`GET /models`, `GET /models/{version}`, `DELETE /models/{version}`). |
| `/api/v1/deployments/active` | Authenticated active model selection/rollback. |
| `/api/v1/recommendations` | Authenticated recommendation serving. |

## Current workflow and limits

1. Commerce backend extracts a snapshot of delivered purchase lines and eligible catalog data, excluding direct customer PII.
2. Recommendation validates and persists the dataset, then accepts a training job.
3. In Compose/worker mode, the worker claims the queued job and persists terminal status. In local mode, the API process runs the background job.
4. Training writes a versioned artifact and chronological offline evaluation metrics when the data supports evaluation. Metrics are informational, not an activation quality gate.
5. An admin explicitly activates a valid model; activation failure leaves the previous active version selected. An earlier valid version can be selected for rollback.
6. Recommendation returns ranked product IDs and evidence reasons. The commerce backend re-checks current visibility, stock and purchase exclusions, and can fall back to delivered-sales popularity if recommendation is unavailable or yields no eligible results.

The implementation does not consume clicks, views, impressions or cart browsing events. It does not automatically promote models, enforce an evaluation quality threshold, or provide production monitoring. See the later sections for dataset contracts, evaluation details, API behavior and current architecture. Sections explicitly labeled proposed/target/historical describe design guidance, not implemented functionality.

## 1. Goal and scope

Build a basic, explainable product recommender for the marketplace using only:

1. **Completed purchases** to learn which products are bought together.
2. **Product catalog data** to find products similar to what a customer has bought.

The recommender does **not** collect or use clicks, product views, impressions, dwell time, cart additions, or other browsing events. A recommendation is personalized from a customer's delivered purchase history. Customers with no delivered purchase history receive a clearly labeled non-personalized fallback.

The two recommendation signals serve different purposes:

- **Co-purchase** finds complementary products that occur in the same delivered checkout.
- **Content similarity** finds products with similar descriptions, categories, brands, and attributes.

The first implementation should favor a small batch pipeline and precomputed product-to-product scores. Do not begin with a large online-learning platform or a deep-learning model.

## 2. Existing backend data to reuse

The backend already represents the required source data:

| Purpose | Source tables and fields |
| --- | --- |
| Checkout / transaction boundary | `orders.id`, `orders.user_id`, `orders.created_at` |
| Per-shop fulfillment status | `shop_orders.order_id`, `shop_orders.status` |
| Items in a transaction | `order_items.shop_order_id`, `order_items.product_id`, `order_items.variant_id`, `order_items.quantity`, `order_items.unit_price` |
| Product features | `products.id`, `products.name`, `products.description`, `products.category_id`, `products.brand_id`, `products.status` |
| Product taxonomy | `categories.id`, `categories.name`, `categories.parent_id`; `brands.id`, `brands.name` |
| SKU-specific features | `product_variants.id`, `product_variants.attributes`, `product_variants.is_active` |
| Current sale eligibility | Product/shop/category status, variant status, and inventory availability |

Relevant backend definitions are in `ecom-backend/app/modules/orders/models.py` and `ecom-backend/app/modules/catalog/models.py`. Checkout stores a product/variant identity and attribute snapshot on each order item. The catalog also already calculates delivered sales using `shop_orders.status = 'DELIVERED'`.

### Purchase qualification rule

For training and customer purchase history, count an item as purchased **only when its own `shop_orders.status` is `DELIVERED`**. Exclude `PENDING`, `CONFIRMED`, `PROCESSING`, `SHIPPED`, and `CANCELLED` shop orders. Do not qualify items solely from the parent `orders.status`: a marketplace order can contain one delivered shop order and another cancelled shop order.

Use `orders.id` as the transaction key when building co-purchase baskets. This preserves products bought from different shops in the same checkout. `shop_orders.id` is the fulfillment unit, not the marketplace-wide basket.

For recommendation at product level, map variants to their parent `product_id`; do not treat sizes or colors as different recommendation products. Use `quantity` for reporting or a capped weight if useful, but deduplicate a product within a basket for pair counting so purchasing several units does not create several independent co-purchase observations.

## 3. Data contracts

### 3.1 Training purchase rows

Extract one row per qualifying order item, then deduplicate to one `(order_id, product_id)` pair for basket calculations:

```text
order_id       stable transaction ID used only for grouping
product_id     backend product UUID; preserve as the serving/catalog join key
purchased_at   orders.created_at (UTC), used for time windows and temporal evaluation
quantity       order item quantity, retained for audit/optional capped weighting
```

`user_id` is required by the current dataset schema because offline evaluation measures personalized recommendations over a customer's chronological purchase history; it is not used to calculate global co-purchase scores. Export it as the backend user UUID (or a stable pseudonymous identifier if the export/evaluation contract is changed consistently). Keep customer names, email, phone, address, and payment details out of the training snapshot. Online serving still keeps customer identity and order history in the commerce backend and sends only purchased product IDs to Recommendation.

A transaction should contain all delivered items from its checkout. Build baskets by joining `order_items -> shop_orders -> orders`, filtering the shop order to `DELIVERED`, and grouping on `orders.id`. If only some shop orders from a checkout were delivered, include only those delivered shop-order items.

### 3.2 Product catalog snapshot

Export one current row per recommendable product, with stable backend IDs:

```text
product_id       backend products.id (canonical ID)
name             products.name
description      products.description (nullable; trim and normalize text)
category_id      products.category_id
category_path    category and ancestor names, where available
brand_id         products.brand_id (nullable)
brand_name       brands.name, where available
attributes       normalized product-level attributes plus selected variant attributes
product_status   current moderation/publication state
shop_status      current shop state
variant_status   whether at least one active variant exists
available_stock  current available quantity, if catalog snapshot supports it
```

`description` is optional in the existing schema, and current `attributes` are stored on variants as free-form JSON. Therefore, content recommendations can start with the available fields, but data quality will improve if product-level attributes are added and seller-entered attribute names/values are normalized by category. Keep SKU-only features (such as size or color) separate from common product features; do not blindly concatenate every variant as if it were a product-level fact.

Only products that are approved/published and have an active shop/category should enter the serving candidate catalog. Availability can change after a model snapshot; the backend must make a final live eligibility check before returning or displaying a recommendation.

### 3.3 ID and schema rules

- Preserve backend product UUIDs end to end. Dataset row positions, dataframe indexes, and model-internal integer IDs are not public product IDs.
- If an algorithm needs integer indexes, maintain a versioned mapping `internal_item_index <-> product_id` with the model artifact.
- Reject or quarantine order rows that reference missing products; record counts and reasons rather than silently dropping them.
- Persist snapshot time, source range, row counts, delivered-order count, distinct product count, and schema version with every dataset.
- Treat deleted, rejected, inactive, and out-of-stock products as serving filters, not as evidence that prior purchases did not happen.

## 4. Data preparation and transformations

### 4.1 Build purchase baskets

1. Join delivered shop-order lines to their parent marketplace order.
2. Project to `(order_id, product_id, purchased_at, quantity)`.
3. Remove duplicate `(order_id, product_id)` pairs for co-purchase counting.
4. Exclude invalid rows (missing IDs, non-positive quantity, missing catalog mapping) and emit data-quality counts.
5. Optionally limit training to a configured lookback window. Store that window in the dataset metadata so runs are reproducible.

Example logical basket table:

```text
order_id | product_id | purchased_at
---------|------------|-------------
O1       | P10        | 2026-01-05
O1       | P25        | 2026-01-05
O2       | P10        | 2026-01-08
O2       | P31        | 2026-01-08
```

The first checkout is the basket `{P10, P25}`. It contributes one observation to the unordered pair `(P10, P25)`.

### 4.2 Compute co-purchase candidates

For each basket, generate unique unordered product pairs. Aggregate:

```text
pair_count(A, B) = number of distinct delivered orders containing both A and B
item_count(A)    = number of distinct delivered orders containing A
order_count      = number of distinct delivered orders in the dataset
```

Discard pairs with insufficient support (configurable minimum pair count) to avoid promoting accidental one-off pairs. Rank remaining pairs with a simple association measure such as **lift**:

```text
support(A, B) = pair_count(A, B) / order_count
confidence(A -> B) = pair_count(A, B) / item_count(A)
lift(A, B) = pair_count(A, B) * order_count / (item_count(A) * item_count(B))
```

Use support as a reliability guard and confidence/lift for ranking; do not rank exclusively by raw count, which tends to recommend only globally popular products. Store a directed serving row for both directions when appropriate, but preserve the symmetric pair statistics used to derive it. Keep a small top-N neighbor list per source product.

The co-purchase output should contain at least:

```text
source_product_id, candidate_product_id,
pair_count, source_count, candidate_count,
confidence, lift, model_version, computed_at
```

### 4.3 Build content features and product similarity

Create a normalized feature document for each product by combining:

- Name and description text.
- Category name and ancestor category names.
- Brand name, when present.
- Normalized product-level attributes, when available.

Preprocess deterministically: lowercase/case-fold, normalize whitespace and Unicode, remove empty values, normalize known aliases/units, and keep categorical attributes as explicit tokens. Do not put volatile fields such as current stock, price, timestamps, or seller IDs into the text similarity document by default.

For the MVP, use a transparent sparse text representation such as TF-IDF over the normalized product document, optionally combined with exact-match boosts for category/brand/important attributes. Calculate cosine similarity between products and keep the top-N similar candidates per product. This does not require product embeddings or a vector database.

The content output should contain:

```text
source_product_id, candidate_product_id,
content_similarity, matched_feature_summary,
model_version, computed_at
```

`matched_feature_summary` supports a truthful explanation (for example, “same category and brand”); do not claim a feature matched if it did not.

### 4.4 Combine signals for a customer's history

At serving time, the backend supplies the product IDs from the customer's delivered purchase history. For each purchased product, retrieve:

- Co-purchase neighbors from the latest co-purchase table/artifact.
- Content-similar products from the latest content table/artifact.

Aggregate candidate evidence across the customer's purchased products. A simple initial score is:

```text
final_score(candidate) =
    alpha * normalized_co_purchase_score(candidate)
  + beta  * normalized_content_score(candidate)
```

Start with `alpha = 0.7`, `beta = 0.3` when a candidate has sufficiently supported co-purchase evidence. If no supported co-purchase candidates are available for that history, use content similarity alone (`beta = 1.0` after normalization). These are initial defaults, not claimed optimal values; tune only with offline evaluation. Cap per-source contribution so one purchased product or a large quantity does not dominate. Optionally give more weight to more recent delivered purchases using a documented time-decay parameter; do not introduce browsing events.

Then:

1. Remove every product already present in the customer's delivered purchase history.
2. Merge duplicate candidates from different purchased products and retain per-signal scores/reasons.
3. Apply a deterministic tie-break (for example, candidate product UUID) so results are reproducible.
4. Return the top K product IDs, scores, model version, and explanation codes.
5. In the backend, filter against the latest product/shop/category/variant status and available stock before returning displayable products. Refill from lower-ranked candidates if a candidate fails the live check.

For a customer with no delivered purchases, this method has no personal seed products. Return a clearly marked fallback such as most frequently purchased eligible products, or a category-independent catalog fallback. Do not describe that result as personalized. Its purchase counts must use delivered orders only.

## 5. Batch and serving architecture

### Batch path

1. **Extract:** A controlled backend/admin job creates a consistent snapshot of delivered purchase rows and eligible product metadata. Use bounded time ranges and pagination; do not expose the production database to arbitrary Recommendation service queries.
2. **Validate:** Check schema, IDs, statuses, null rates, attribute coverage, transaction counts, and unexpected distribution changes. Mark synthetic/demo data explicitly and never mix it silently with real purchases.
3. **Prepare:** Build baskets and normalized product documents as described above.
4. **Train/compute:** Generate co-purchase statistics and TF-IDF/content neighbors.
5. **Evaluate:** Compare against simple baselines using a temporal holdout (see Section 6).
6. **Publish artifact:** Store neighbor tables, feature/index-to-product mapping, parameters, dataset snapshot ID, metrics, code version, and model version together.
7. **Promote:** Make a model active only after validation succeeds. Retain the previous active version for rollback.

A full retrain can be run on demand for the thesis/demo and periodically when data changes. Begin with a scheduled/manual batch job; streaming updates are unnecessary for the MVP.

### Online request path

```text
Customer request
    -> commerce backend authenticates customer
    -> backend loads delivered product history
    -> backend calls recommender with product IDs and K
    -> recommender returns ranked candidate product IDs + scores/reasons/version
    -> backend applies current visibility and inventory checks
    -> storefront renders eligible products and explanation
```

Keep customer identity and order history inside the backend when feasible. The recommender needs only the purchased product IDs for this request; it does not need customer PII. The serving API must validate the input, cap K and history length, return a stable response schema, and avoid exposing internal counts or another customer's data. The backend uses a clearly labeled delivered-sales popularity fallback when the customer has no delivered purchase history, the Recommendation service is unavailable, or no eligible Recommendation candidates remain after live catalog and stock filtering.

Suggested conceptual request:

```json
{
  "purchased_product_ids": ["<backend-product-uuid-1>", "<backend-product-uuid-2>"],
  "limit": 10
}
```

Suggested conceptual response:

```json
{
  "model_version": "rec-<version>",
  "items": [
    {
      "product_id": "<backend-product-uuid>",
      "score": 0.82,
      "reasons": ["frequently_bought_together", "similar_category"]
    }
  ]
}
```

Recommendation serving accepts up to 100 seed IDs and 500 exclusion IDs. With an active artifact it combines normalized co-purchase and content neighbor scores, filters seed/excluded products, and returns deterministic top-K IDs with the model version and evidence reasons. Products already purchased outside the submitted seed/exclusion IDs cannot be filtered by the Recommendation service; the backend must send the full exclusion set or perform a final exclusion check. The response score is a relative ranking score, not a purchase probability. Catalog eligibility and inventory are snapshot data, so the backend must re-check current product/shop/variant status and stock before display. The initial content signal has a generic `similar_content` reason; it does not assert an exact category/brand match.

Dataset snapshot ingestion is a controlled backend/admin upload: the commerce backend creates a consistent export of delivered purchase rows and eligible catalog metadata, then submits it to Recommendation. Recommendation does not connect to the commerce database. The current export includes `user_id` for chronological personalized evaluation and excludes direct customer PII. Authenticated `POST /api/v1/training-jobs` validates a stored dataset and persists a queued job; `GET /api/v1/training-jobs/{job_id}` returns its persisted status. In local mode, the API executes jobs in-process and stores datasets, jobs, models, and deployment selection under `ARTIFACT_DIR/`. In Compose mode, dataset snapshots and model artifact JSON objects are stored in MinIO, while job/model/deployment metadata is stored in the Recommendation PostgreSQL database; the separate `recommendation-worker` claims queued jobs and trains them. Training computes co-purchase neighbors, TF-IDF content neighbors, and chronological evaluation metrics when the dataset has evaluable user history. Training does not promote a model automatically.

Model artifacts use `artifact_schema_version: 1`. Authenticated registry endpoints list valid artifact summaries and retrieve model metadata. Training runs chronological offline evaluation and stores `evaluation_status` plus metrics when there are evaluable interactions; otherwise the status is `not_evaluated`. This metric is informational: activation validates artifact structure but does not enforce a quality threshold. `PUT /api/v1/deployments/active` validates an artifact before selecting it; a failed activation leaves the previous version selected. In local mode the active selection is stored in `ARTIFACT_DIR/deployments/active.json`; in Compose it is stored in PostgreSQL metadata. Activating an earlier version is the rollback operation. `GET /api/v1/deployments/active` returns the current selection, and readiness is `200` only when that active artifact remains readable and valid. With no active model, the Recommendation endpoint returns `503 model_unavailable`; the backend converts this unavailable-service response to its delivered-sales popularity fallback. Empty or unknown seeds produce no personalized candidates, so the backend uses the same fallback path.

### Dataset snapshot API

Both dataset endpoints require `X-API-Key`. `POST /api/v1/datasets` accepts the complete snapshot and returns `201 Created` with a generated `dataset_id`, `status: "ready"`, metadata and the stored rows. `GET /api/v1/datasets/{dataset_id}` returns the same persisted document; unknown IDs return `404 dataset_not_found`. In local mode, the service stores documents under `ARTIFACT_DIR/datasets/<dataset_id>.json` (default `artifacts/datasets/`) using an atomic file replacement. In the Compose deployment, snapshot and artifact objects are stored in MinIO while dataset/job/model/deployment metadata is stored in PostgreSQL. Back up both stores; local file mode is intended for development and single-instance use.

The default MinIO bucket `recommendation-artifacts`, PostgreSQL database `recommendation_db`, and `recommendation_*` metadata table names are used in Compose; Compose can override bucket/database names through environment variables. The metadata database uses PostgreSQL in Compose and defaults to SQLite for local mode.

#### Training job execution

In local mode, the API's in-process background execution is suitable for development and tests, not a durable distributed queue. In worker mode, the API writes queued state to metadata PostgreSQL and the separate worker claims and updates persisted job status while training. Training computes chronological evaluation metrics when the snapshot contains evaluable user history; otherwise it reports `not_evaluated`. Metrics are informational only: quality-gated promotion and monitoring are not implemented.

#### Deployment selection

The file-backed deployment registry is suitable for a single-process local instance. Compose mode stores deployment metadata in PostgreSQL and artifacts in MinIO, allowing the API and worker to share state. Neither mode automatically promotes a model after training.

#### Storage mode summary

| Mode | Dataset and model artifacts | Job/model/deployment metadata | Training execution |
| --- | --- | --- | --- |
| Local development | `ARTIFACT_DIR` files | `ARTIFACT_DIR` files | API process background task |
| Compose deployment | MinIO bucket `recommendation-artifacts` (configurable) | PostgreSQL database `recommendation_db`, `recommendation_*` tables (configurable database) | `recommendation-worker` |

The storage names in the Compose row are compatibility identifiers; do not rename them without a separate data migration.

#### Upload validation

All timestamps must include a timezone; purchase quantities must be positive; catalog product IDs must be unique; each purchase product ID must be present in the catalog snapshot; purchase times must fall within `source_range` and not be after `snapshot_at`. The current API caps uploads at 500,000 purchase rows and 200,000 catalog rows. Metadata records schema version, source/range/snapshot timestamps, row counts, delivered order count, distinct purchase products, catalog product count, and creation time. Each purchase row requires `order_id`, `user_id`, `product_id`, timezone-aware `purchased_at`, and positive `quantity`; `user_id` supports chronological personalized evaluation and is not used in global co-purchase counting. Only send delivered purchase rows and catalog-approved products according to the source export process; the service validates structure and mappings but does not independently verify commerce database statuses. Do not include customer names, email, phone, address, or payment data.

Required upload shape:

```json
{
  "source": "commerce_backend_export",
  "snapshot_at": "2026-11-13T00:00:00Z",
  "source_range": {
    "start": "2026-01-01T00:00:00Z",
    "end": "2026-11-13T00:00:00Z"
  },
  "purchase_rows": [
    {
      "order_id": "10000000-0000-0000-0000-000000000001",
      "user_id": "30000000-0000-0000-0000-000000000001",
      "product_id": "20000000-0000-0000-0000-000000000001",
      "purchased_at": "2026-11-12T12:00:00Z",
      "quantity": 2
    }
  ],
  "catalog_rows": [
    {
      "product_id": "20000000-0000-0000-0000-000000000001",
      "name": "Example product",
      "description": null,
      "category_id": null,
      "category_path": [],
      "brand_id": null,
      "brand_name": null,
      "attributes": {},
      "product_status": "APPROVED",
      "shop_status": "ACTIVE",
      "variant_status": true,
      "available_stock": 12
    }
  ]
}
```

#### Implemented capabilities

Dataset upload/lookup, training job submission/status, artifact registry reads, active-model selection/rollback, readiness checks, recommendation serving, chronological offline evaluation, and the backend delivered-sales popularity fallback are implemented. With `STORAGE_BACKEND=minio` and `TRAINING_EXECUTION=worker`, snapshots and model artifact JSON objects are stored in MinIO, Recommendation dataset/job/model/deployment metadata is stored in PostgreSQL, and the worker processes queued jobs. The default local/file-backed mode remains available for development and tests. Evaluation is not a promotion gate; automatic quality-gated promotion and operational monitoring remain unimplemented.

## 6. Offline evaluation and acceptance criteria

Use a **time-based holdout**, not a random line split:

1. Choose a cutoff timestamp.
2. Build co-purchase and content candidates only from delivered orders before the cutoff and catalog data available at the training snapshot.
3. For each customer with earlier delivered history, use that customer's later delivered purchases as relevant items.
4. Remove products already bought before the cutoff from candidates.
5. Evaluate top-K results on customers with at least one earlier purchase and at least one later delivered purchase.

Report at minimum:

- `Recall@K`: fraction of later purchased products recovered in the top K.
- `NDCG@K`: rewards relevant products ranked higher.
- Catalog coverage: fraction of eligible products that can appear as recommendations.
- Evaluation population and transaction counts, so sparse results are visible.

Compare these baselines separately:

1. Delivered-sales popularity (non-personalized baseline).
2. Content-only.
3. Co-purchase-only.
4. Combined co-purchase + content.

Promotion criteria should be declared before comparing models. At minimum, the combined method should beat or provide a defensible trade-off against the popularity baseline on held-out Recall@K/NDCG@K without collapsing catalog coverage. If there is too little real data for stable metrics, label the run **demo/insufficient evidence**; synthetic data can validate the pipeline mechanics but cannot establish real recommendation quality.

Do not use clicks, views, impressions, or add-to-cart outcomes in training or evaluation. This MVP's offline evaluation target is later delivered purchase only.

## 7. Serving and data monitoring

Monitor the pipeline without collecting browsing behavior:

- Snapshot timestamp, delivered order count, distinct products, number of baskets and qualifying pairs.
- Missing/invalid product IDs and catalog feature coverage.
- Percentage of products with descriptions, category, brand, and normalized attributes.
- Co-purchase support distribution and content-neighbor coverage.
- Active model version, dataset snapshot, training/evaluation status, duration, and errors.
- Recommendation request latency/error rate and percentage of requests using content-only or fallback.
- Percentage of returned candidates removed by current visibility/stock filters.

Do not interpret service health as recommendation quality. Keep quality metrics attached to a dataset snapshot and model version. No click-through or impression metrics are in scope.

## 8. Database changes: required versus optional

### Not required for the first version

- A new purchase-history table: existing orders/order-items already provide it.
- Click/view/event tables: explicitly out of scope.
- A vector database: TF-IDF and precomputed neighbors are sufficient for a basic catalog.
- A customer-to-product recommendation table: the backend can supply the customer's product history at request time.

### Recommended small improvements

1. Add product-level normalized attributes, while retaining variant-level attributes for SKU differences. This avoids duplicating common product facts across variants and improves content similarity.
2. Define category-specific attribute keys, value normalization, and units. This prevents equivalent values from fragmenting into unrelated features.
3. Consider `shop_orders.delivered_at` if reliable delivery-time filtering is needed at scale. It is not a blocker: status history currently records status changes.
4. Add indexes only after checking the extraction query plan and data volume. Likely candidates are status/time filtering and order-item joins; avoid speculative indexes.

Recommendation scores and model artifacts are derived data, not canonical commerce facts. They can initially live as versioned Recommendation artifacts; add a database table for product neighbors only if the chosen serving implementation requires it. Never overwrite order history with derived recommendations.

## 9. Implementation phases and deliverables

### Phase 1 — Data contract and readiness

- Confirm the delivered shop-order filter and cross-shop grouping on `orders.id`.
- Inspect real row counts, cancellation/delivery distribution, repeat purchases, product metadata completeness, and variant attribute consistency.
- Define the snapshot schema, product ID mapping, lookback period, and data-quality report.
- Decide whether to add product-level attributes before extraction; keep the first batch compatible with current nullable fields.

**Exit condition:** a reproducible snapshot can be generated without PII and every order item maps to a backend product UUID.

### Phase 2 — Baseline recommenders

- Implemented delivered-sales popularity for cold-start fallback in the backend.
- Implement co-purchase support/confidence/lift and top-N neighbors.
- Implement normalized TF-IDF product similarity.
- Add deterministic candidate merge, already-purchased exclusion, reasons, and live backend eligibility filtering.

**Exit condition:** known toy baskets produce expected pairs; similar product descriptions/categories produce sensible neighbors; cancelled/unshipped items never count as purchases.

### Phase 3 — Evaluation and model lifecycle

- Build temporal train/holdout split and report Recall@K, NDCG@K, and coverage for each baseline.
- Save dataset snapshot ID, parameters, item mapping, metrics, code version, and model version.
- Add validation and promotion/rollback behavior; mark synthetic runs conspicuously.

**Exit condition:** a model version can be evaluated, promoted, served, and rolled back reproducibly.

### Phase 4 — Backend integration

- Add a backend-controlled extraction/job contract.
- Add an authenticated backend-to-Recommendation recommendation request using purchased product UUIDs.
- Have the backend re-fetch/filter current product details and stock; never trust stale catalog eligibility in a model artifact.
- Add a storefront section that distinguishes “Frequently bought together” from “Similar to products you purchased.”
- Implemented a backend-safe fallback if the service is unavailable or returns no eligible candidates.

**Exit condition:** a signed-in customer can receive recommendations from delivered purchase history and unavailable/already-purchased products are excluded.

### Phase 5 — Operational verification

- Test empty history, one purchased product, sparse co-purchase, cross-shop checkout, partial delivery/cancellation, inactive products, sold-out variants, invalid IDs, and recommender outage.
- Verify that the API never returns another customer's history or PII.
- Verify extraction/evaluation never use click/view data.
- Compare production data counts against the snapshot report and show model/data version in admin operations.

**Exit condition:** the purchase-only pipeline is repeatable, its recommendation quality evidence is labeled accurately, and its fallback behavior is observable.

## 10. Final decision

Implement a **hybrid item-to-item recommender**:

1. Delivered orders provide cross-shop transaction baskets for co-purchase.
2. Product name, description, taxonomy, brand, and normalized attributes provide content similarity.
3. Offline batch jobs generate versioned top-N neighbor lists.
4. At request time, the backend sends only the customer's previously purchased product IDs; Recommendation merges neighbor evidence and returns candidate product IDs, scores, reasons, and model version.
5. The backend excludes already-purchased products and revalidates current product/shop/variant availability.
6. Evaluation uses later delivered purchases only, with popularity/content/co-purchase baselines.

This is enough for a basic, explainable recommendation feature and avoids collecting browsing events or introducing unnecessary database complexity.

## 11. Target code structure and clean architecture

### 11.1 Scope and current state

The following is the **proposed refactoring target**, not the structure already implemented. There is no single universally correct folder tree; the goal is explicit responsibilities, inward dependencies, and independently testable behavior without unnecessary abstractions.

The first extraction is implemented: `app/representation/api/v1/routes.py` only composes endpoint routers. `application/datasets.py` and `application/training.py` own use-case orchestration, consuming contracts in `application/ports.py`. `bootstrap.py` wires local file stores or MinIO/PostgreSQL metadata stores, and the trainer; API dependency providers expose the use cases. When `TRAINING_EXECUTION=worker`, `app/infrastructure/worker.py` claims persisted jobs. ML computation and chronological evaluation live in `infrastructure/trainer.py`, `co_purchase.py`, `content_similarity.py`, and `application/evaluation.py`. Dataset validation schemas live in `v1/dataset_schemas.py`; other request contracts live in `v1/schemas.py`. Endpoints translate business errors from `domain/errors.py` to the existing HTTP responses.

The tree below remains the longer-term target, not an exact inventory. The `endpoints` package has been renamed from the earlier `enpoints` typo, while flat infrastructure modules and current persistence paths are retained to keep changes focused. Domain snapshot/lifecycle models, a dedicated scheduler adapter, centralized error mapping, and a full test-directory split are not implemented yet. The current implementation supports both local in-process execution and a separate worker using shared MinIO/PostgreSQL-backed stores, as well as staged Parquet batch dataset uploads (`application/parquet_datasets.py`).

### 11.2 Proposed directory tree

```text
ecom-recommendation/
├── app/
│   ├── main.py                         # Create FastAPI app; include versioned router
│   ├── bootstrap.py                    # Composition root: construct and wire adapters/use cases
│   ├── core/
│   │   └── config.py                   # Environment settings and secret configuration
│   ├── domain/
│   │   ├── dataset.py                  # Snapshot types and dataset consistency rules
│   │   ├── training.py                 # Job status, timestamps, allowed transitions
│   │   ├── artifact.py                 # Model version, lineage, neighbor output types
│   │   └── errors.py                   # Business errors; no HTTP status codes
│   ├── application/
│   │   ├── ports/
│   │   │   ├── storage.py              # Dataset, job, artifact repository contracts
│   │   │   └── training.py             # Trainer and job scheduler contracts
│   │   └── use_cases/
│   │       ├── datasets.py             # Create/get validated dataset snapshots
│   │       └── training.py             # Submit/get jobs; execute training lifecycle
│   ├── infrastructure/
│   │   ├── persistence/
│   │   │   ├── dataset_store.py        # File-backed dataset repository
│   │   │   ├── training_store.py       # File-backed job and model artifact repositories
│   │   │   └── json_store.py           # Shared atomic JSON I/O, only where actually reused
│   │   ├── ml/
│   │   │   ├── trainer.py              # Batch pipeline implementing the trainer contract
│   │   │   ├── co_purchase.py          # Basket deduplication, counts, confidence/lift
│   │   │   └── content_similarity.py   # Text normalization, TF-IDF, cosine neighbors
│   │   └── jobs/
│   │       └── background.py           # In-process scheduling adapter for the MVP
│   └── representation/
│       └── api/
│           ├── dependencies.py         # FastAPI providers accessing composition-root wiring
│           ├── security.py             # X-API-Key verification
│           ├── exception_handlers.py   # Map known application/domain errors to safe HTTP errors
│           └── v1/
│               ├── routes.py           # Router aggregation only
│               ├── schemas/
│               │   ├── dataset.py      # Pydantic dataset request/response contracts
│               │   ├── training.py     # Pydantic training request/response contracts
│               │   └── model.py        # Existing model/deployment/recommendation contracts
│               └── endpoints/
│                   ├── route_dataset.py
│                   ├── route_training.py
│                   ├── route_model.py
│                   ├── route_recommendation.py
│                   └── route_health.py
├── tests/
│   ├── conftest.py                     # Shared fixtures, isolated artifact roots, fake adapters
│   ├── unit/
│   │   ├── domain/                     # Dataset invariants and job transitions
│   │   ├── application/                # Use cases with fake storage/trainer/scheduler
│   │   └── ml/                         # Toy basket and content similarity calculations
│   ├── integration/                    # File persistence and authenticated API contracts
│   └── e2e/                            # Upload snapshot → submit job → inspect terminal result
├── artifacts/                          # Runtime output, not Python source or committed datasets
│   ├── datasets/
│   ├── training-jobs/
│   └── models/
├── pyproject.toml
└── README.md
```

Package directories should include `__init__.py` where required by the project's packaging convention; these files are omitted above for readability. Do not create empty modules merely to match the tree. Split existing responsibilities incrementally, and add future model-serving implementations only when that feature is implemented.

### 11.3 Layer responsibilities and dependency rules

| Layer | Owns | Must not own |
| --- | --- | --- |
| Domain | Dataset invariants, job lifecycle, stable artifact types | FastAPI, filesystem operations, environment loading, scikit-learn |
| Application | Use-case orchestration and the ports it needs | HTTP responses, concrete stores, TF-IDF implementation, framework scheduling |
| Infrastructure | Local/MinIO storage, PostgreSQL metadata, ML computation, local background execution and worker adapters | HTTP response contracts or decisions about promotion policy |
| Representation | Request parsing, authentication, DTO mapping, HTTP error mapping | Training algorithms, direct file reads/writes, job state transitions |
| Composition root | Constructing concrete adapters and injecting dependencies | Business logic or algorithm implementation |

Source dependencies point inward:

```text
representation → application → domain
infrastructure → application ports / domain
main + bootstrap → concrete adapters and application wiring
```

`application` must not import `infrastructure` or `representation`. Domain code must not import outer layers. Routes obtain configured use cases through dependency providers instead of constructing `Settings`, `DatasetStore`, or `TrainingStore` themselves. Dependency providers may access bootstrap wiring; keep that wiring out of handlers.

Use small `Protocol` contracts for the storage, trainer, and scheduling boundaries that use cases actually consume. Do not add a generic repository framework, service locator, base controller, or interface for every helper. Keep internal types distinct from HTTP schemas where their responsibilities differ; do not duplicate identical models without a concrete reason. HTTP field validation belongs in Pydantic schemas, while rules that must also hold for worker or CLI execution belong in the domain.

### 11.4 Mapping existing code to the target

| Current component | Target responsibility |
| --- | --- |
| `routes.py`: `TrainingJobCreate`, `RecommendationRequest`, `DeploymentUpdate` | API `schemas/` modules |
| `routes.py`: `create_training_job`, `get_training_job` | Thin training endpoints delegating to application use cases |
| `routes.py`: `_run_training_job` | Application training execution use case; invoked by a scheduling adapter |
| `routes.py`: `_build_recommendation_artifact` | Infrastructure trainer composing co-purchase and content modules |
| `routes.py`: `get_dataset_store`, `get_training_store` | Concrete construction in bootstrap; API dependency providers expose use cases |
| `endpoints/route_dataset.py`: schemas, validators, save/get orchestration | API schemas, domain snapshot invariants, application dataset use cases |
| `infrastructure/dataset_store.py`, `training_store.py`, `metadata_stores.py`, `object_store.py` | Local and MinIO/PostgreSQL persistence adapters behind application storage ports |
| `v1/security.py` and shared error helper | API authentication and safe exception mapping; no HTTP exceptions in inner layers |
| `routes.py`: model/deployment/recommendation/health handlers | Separate endpoint modules; retain explicit unavailable behavior until implemented |
| `tests/test_api.py` | Preserve contract coverage, then distribute tests by unit/integration/E2E responsibility |

### 11.5 Training execution flow

```text
POST /training-jobs
  → HTTP schema + authentication
  → submit-training use case
  → dataset repository: verify snapshot exists
  → job repository: persist queued record
  → scheduler port: schedule execution
  → HTTP 202 with job_id

scheduled execution
  → execute-training use case
  → persist running state
  → load snapshot through repository
  → trainer port: compute co-purchase and content features
  → artifact repository: persist versioned output and dataset lineage
  → persist succeeded or failed state

GET /training-jobs/{job_id}
  → get-job use case → job repository → response schema
```

In local mode, the scheduling adapter wraps the in-process background mechanism. In worker mode, the API persists the queued record and the separate worker claims it through the metadata database before executing the job; the worker persists `running`, `succeeded`, or `failed` state. If execution fails, retain a safe error code/message in the job and detailed diagnostics in server logs, without leaking secrets or internal filesystem paths.

Persist model version, source dataset ID, feature parameters, item-ID mapping where applicable, and artifact schema version together. Neighbor artifacts are derived outputs, not evidence that evaluation or promotion passed. Training execution must not implicitly activate a model.

### 11.6 Incremental refactoring and acceptance checks

1. Preserve the existing test baseline and public `/api/v1` paths, authentication, status codes, request fields, and response fields. Separate intentional contract changes from structural refactoring.
2. Extract request/response schemas and endpoint modules; make `v1/routes.py` an aggregator. Verify the same routes remain in OpenAPI.
3. Extract pure feature calculations and the trainer adapter. Add toy-data tests for duplicate basket items, confidence/lift, deterministic ordering, self-exclusion, and sparse content.
4. Introduce only the required ports and use cases; move dependency construction to bootstrap. Move snapshot rules to the domain without weakening existing validation.
5. Move file persistence behind those ports and consolidate genuinely duplicated atomic JSON I/O. Preserve the current artifact directory layout unless a separately tested migration is needed.
6. Separate tests by responsibility. Run the full Recommendation service suite, lint, and API contract checks after each extraction; target at least 80% coverage for changed logic and test the complete dataset-to-artifact flow.

Completion means HTTP handlers contain only transport concerns, inner layers run without a FastAPI app, ML calculations can be tested without storage, file adapters can be tested in temporary directories, and existing public behavior remains intact. The current implementation has a PostgreSQL-backed worker queue, model registry, chronological offline evaluation, deployment selection, and recommendation serving; quality-gated promotion and production monitoring remain separate implementation tasks.

FastAPI routing/dependency composition reference: [Bigger Applications — Multiple Files](https://fastapi.tiangolo.com/tutorial/bigger-applications/). The layer boundaries above are a project design choice, not a directory layout mandated by FastAPI.