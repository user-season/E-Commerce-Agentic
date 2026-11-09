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

## Hướng dẫn chạy bằng Git Bash trên Windows

### 1. Chuẩn bị và cài đặt

- Cài **Git for Windows** và mở terminal **Git Bash** (không dùng PowerShell/CMD cho các lệnh dưới đây).
- Cài **Python >= 3.11**, khuyến nghị Python 3.12 như Dockerfile.
- Cài [`uv`](https://docs.astral.sh/uv/); dùng `uv` để tạo môi trường và cài dependency.
- PostgreSQL chỉ cần khi trích xuất dữ liệu thật; Docker Desktop và MLflow là tùy chọn.
- **Tất cả lệnh bên dưới chạy sau khi đã `cd` vào thư mục `ecom-mlops`**.

```bash
# Thay đường dẫn nếu bạn lưu repository ở vị trí khác
cd /d/1_IUH/KLTN/KLTN_Code/ecom-mlops

uv run --python 3.12 python --version
uv venv .venv --python 3.12
source .venv/Scripts/activate

uv pip install --python .venv/Scripts/python.exe -e '.[dev]'

# Kiểm tra CLI sau khi cài đặt
uv run --active ecom-mlops --help

```

Nếu `uv` không tìm thấy, cài theo hướng dẫn chính thức rồi mở lại Git Bash. Nếu Python
3.12 chưa có, bỏ `--python 3.12` để uv tự chọn một Python phù hợp hoặc cài Python 3.12
trước. Trên Windows, Git Bash dùng
`.venv/Scripts/activate`, **không phải** `.venv/bin/activate`.

Nếu gặp lỗi `No virtual environment or system Python installation found`, kiểm tra
`pwd` có kết thúc bằng `/ecom-mlops` chưa và chạy lại `uv venv .venv --python 3.12`.

### 2. Thiết lập biến môi trường

```bash
# Tạo khóa nội bộ ngẫu nhiên, tối thiểu 32 ký tự
export RECOMMENDER_API_KEY="$(uv run --active python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export RECOMMENDER_ARTIFACT_DIR='artifacts'
export RECOMMENDER_MAX_MODEL_AGE_HOURS=168

mkdir -p data artifacts
```

Ứng dụng **không tự đọc `.env`**; cả CLI và API đọc biến môi trường của process.
Các lệnh `export` chỉ áp dụng cho terminal hiện tại. Khi mở terminal mới, cần kích hoạt
lại `.venv` và thiết lập lại các biến. Nếu tạo khóa mới, client cũng phải dùng khóa mới.

Nếu muốn giữ cấu hình để sử dụng lại, có thể tạo file từ mẫu **một lần**, chỉnh bằng
trình soạn thảo, rồi nạp trong Git Bash:

```bash
# Không ghi đè nếu đã có .env
if [ ! -f .env ]; then
  cp .env.example .env
fi

# Trước khi nạp: điền RECOMMENDER_API_KEY >= 32 ký tự và thông tin DB nếu cần.
# Vì đang ở thư mục ecom-mlops, sửa trong .env:
# RECOMMENDER_ARTIFACT_DIR=artifacts
# File được source là mã shell: chỉ nạp file tin cậy, dùng cú pháp KEY='value'.
set -a
source .env
set +a
```

Chọn **một** trong hai cách cấu hình trên. Không nạp nguyên file mẫu chưa chỉnh sửa:
`RECOMMENDER_API_KEY` rỗng sẽ ghi đè khóa vừa tạo. Không commit `.env`, credentials,
snapshot hoặc artifacts. Ngoài localhost, dùng TLS/mạng nội bộ; chỉ backend tin cậy
được giữ bearer key, đây không phải endpoint JWT cho người dùng.

### 3. Chuẩn bị dataset

Chọn **dữ liệu PostgreSQL thật** ở mục tiếp theo, hoặc **dataset demo không cần DB**.
Sau khi có snapshot, tiếp tục bước train → promote → serve.

## Extract existing commerce data

Provide a **SELECT-only PostgreSQL role** with access to catalog, inventory, shops,
orders, order status histories and wishlists. No DDL/DML, role creation or migration
is performed by this service. Database access is only needed by extraction, not serving.

```bash
# Thay user/password/host/database bằng thông tin DB của bạn.
# URL-encode ký tự đặc biệt trong username/password nếu có.
export RECOMMENDER_DATABASE_URL='postgresql+psycopg://readonly:YOUR_PASSWORD@localhost:5432/ecommerce_db'
uv run --active ecom-mlops extract --output data/snapshot-001.json
```

PostgreSQL phải đang chạy và có schema/dữ liệu commerce của hệ thống. Role `readonly`
phải được cấp quyền SELECT trước; service này không tạo database, role hoặc bảng.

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

### Dataset demo không cần PostgreSQL

Nếu chỉ muốn chạy thử, tạo snapshot giả lập với thời gian hiện tại bằng lệnh sau.
File demo được mở ở chế độ `x` để không ghi đè dữ liệu đã có; dùng tên file khác nếu
muốn tạo lại. Đây không phải dữ liệu thật và không đủ để đánh giá chất lượng model.

```bash
uv run --active python - <<'PY'
import json
from datetime import datetime, timezone
from pathlib import Path

snapshot = {
    "captured_at": datetime.now(timezone.utc).isoformat(),
    "products": [
        {
            "product_id": "00000000-0000-0000-0000-000000000001",
            "name": "Mechanical keyboard",
            "category": "Computers",
            "brand": "Demo",
            "description": "Gaming keyboard with mechanical switches",
        },
        {
            "product_id": "00000000-0000-0000-0000-000000000002",
            "name": "Wireless keyboard",
            "category": "Computers",
            "brand": "Demo",
            "description": "Wireless keyboard for office work",
        },
    ],
    "interactions": [],
}
path = Path("data/snapshot-demo.json")
path.parent.mkdir(parents=True, exist_ok=True)
with path.open("x", encoding="utf-8") as stream:
    json.dump(snapshot, stream, ensure_ascii=False, indent=2)
print(f"Created {path}")
PY
```

## 4. Train, evaluate và promote

Vẫn dùng Git Bash ở thư mục `ecom-mlops`, với `.venv` đã kích hoạt và các biến môi trường
đã thiết lập. Chọn đúng dataset và version cho lần chạy:

```bash
# Dữ liệu thật từ bước extract
export DATASET='data/snapshot-001.json'
export MODEL_VERSION='content-v1'

# Nếu chạy demo, dùng hai dòng sau THAY CHO hai dòng trên:
# export DATASET='data/snapshot-demo.json'
# export MODEL_VERSION='demo-v1'

uv run --active ecom-mlops train --dataset "$DATASET" --version "$MODEL_VERSION"

# Dữ liệu thật: promote có kiểm tra chất lượng
uv run --active ecom-mlops promote --version "$MODEL_VERSION"
```

Với dataset demo không có interactions, lệnh promote thông thường sẽ bị từ chối.
**Chỉ cho demo**, dùng lệnh bypass ở dưới thay cho promote thông thường. Không cần
train lại sau khi promote bị từ chối. Mỗi lần train phải dùng version mới, ví dụ
`content-v2` hoặc `demo-v2`; không ghi đè bundle của version đã tồn tại.

### MLflow (tùy chọn)

Không cần MLflow để chạy Recommendation API. Nếu muốn xem lịch sử train, metric và
artifact trên giao diện web, cài thêm dependency, chạy MLflow Tracking Server rồi
train với URI HTTP của server. Tất cả lệnh trong phần này chạy từ thư mục
`ecom-mlops`, sau khi đã kích hoạt `.venv`.

```bash
uv pip install --python .venv/Scripts/python.exe -e '.[tracking]'

mkdir -p mlruns
```

Mở **Git Bash terminal thứ nhất** và chạy MLflow Tracking Server:

```bash
cd /d/1_IUH/KLTN/KLTN_Code/ecom-mlops
source .venv/Scripts/activate

uv run --active mlflow server \
  --host 127.0.0.1 \
  --port 5000 \
  --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root ./mlruns
```

Giữ terminal này đang chạy và mở <http://127.0.0.1:5000> trong trình duyệt. Có thể
kiểm tra server từ Git Bash:

```bash
curl http://127.0.0.1:5000/version
```

Mở **Git Bash terminal thứ hai** để extract và train. Terminal thứ hai phải sử dụng
đúng URI HTTP, không dùng `sqlite:///mlflow.db`, nếu muốn run xuất hiện trên UI:

```bash
cd /d/1_IUH/KLTN/KLTN_Code/ecom-mlops
source .venv/Scripts/activate

export RECOMMENDER_ARTIFACT_DIR='artifacts'
export MLFLOW_TRACKING_URI='http://127.0.0.1:5000'

# Nếu database PostgreSQL đã chạy, trích xuất snapshot mới:
export RECOMMENDER_DATABASE_URL='postgresql+psycopg://USER:PASSWORD@localhost:5432/ecommerce_db'
uv run --active ecom-mlops extract \
  --lookback-days 180 \
  --output data/snapshot-$(date +%Y%m%d-%H%M%S).json

# Dùng đúng tên file snapshot vừa tạo.
export DATASET='data/snapshot-YYYYMMDD-HHMMSS.json'
export MODEL_VERSION='content-YYYYMMDD'
uv run --active ecom-mlops train \
  --dataset "$DATASET" \
  --version "$MODEL_VERSION"
```

Nếu đã có snapshot, bỏ qua lệnh `extract` và đặt `DATASET` trực tiếp:

```bash
export MLFLOW_TRACKING_URI='http://127.0.0.1:5000'
export DATASET='data/snapshot-001.json'
export MODEL_VERSION='content-v1'

uv run --active ecom-mlops train \
  --dataset "$DATASET" \
  --version "$MODEL_VERSION"
```

Sau khi train thành công, tải lại <http://127.0.0.1:5000>. Experiment
`ecom-recommendation` sẽ hiển thị run mới. Run chứa parameters
`max_features`, `products`, `interactions`, các metric đánh giá, tags về model/snapshot
và artifact dưới `model/` gồm `features.npz`, `ranking.json` và `manifest.json`.

Để promote model sau khi kiểm tra metric:

```bash
uv run --active ecom-mlops promote --version "$MODEL_VERSION"
```

Với dataset demo chưa đủ dữ liệu đánh giá, chỉ dùng cho demo:

```bash
uv run --active ecom-mlops promote \
  --version "$MODEL_VERSION" \
  --allow-unvalidated
```

MLflow cũng có thể được dùng trực tiếp với SQLite mà không chạy UI server:

```bash
export MLFLOW_TRACKING_URI='sqlite:///mlflow.db'
uv run --active ecom-mlops train \
  --dataset "$DATASET" \
  --version "$MODEL_VERSION"
```

Tuy nhiên, khi mở UI bằng `mlflow server`, nên dùng
`MLFLOW_TRACKING_URI='http://127.0.0.1:5000'` trong terminal train để client ghi
qua đúng Tracking Server. Không chạy đồng thời hai server dùng cùng port `5000`.

Nếu UI không có run, kiểm tra:

```bash
echo "$MLFLOW_TRACKING_URI"
curl http://127.0.0.1:5000/version
```

URI của terminal train phải là `http://127.0.0.1:5000`. Dừng MLflow server bằng
`Ctrl+C`. Không commit `mlflow.db`, `mlruns`, snapshot hoặc model artifacts.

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

```bash
# Chỉ cho dataset demo/thử nghiệm; không dùng để bỏ qua validation production
uv run --active ecom-mlops promote --version "$MODEL_VERSION" --allow-unvalidated
```

Promotion atomically updates `champion.json`. Restart all API workers to activate it.
Rollback uses the same promote command with an older version (or pins
`RECOMMENDER_MODEL_VERSION` at deployment). Never mutate an existing version directory.
If MLflow logging fails, the local candidate remains saved but is **not** promoted;
use a new version on retry. Retraining/scheduling is an external job: run extract,
train, validate, promote and rollout in that order. No background scheduler is started
inside API workers, and no unattended production promotion is enabled.

## 5. Khởi chạy service

Chạy sau khi promote thành công, trong terminal đã cấu hình ở trên:

```bash
uv run --active ecom-mlops serve --host 127.0.0.1 --port 8001
```

Giữ terminal này mở. Truy cập:

- Swagger UI: <http://127.0.0.1:8001/docs>
- OpenAPI: <http://127.0.0.1:8001/openapi.json>
- Liveness: <http://127.0.0.1:8001/health>
- Readiness: <http://127.0.0.1:8001/ready>

Nhấn `Ctrl+C` để dừng service. Khi promote version mới, cần dừng và chạy lại service
để nạp model mới. Nếu đã đặt `RECOMMENDER_MODEL_VERSION`, API sẽ dùng version được pin
thay vì `champion.json`; bỏ pin bằng `unset RECOMMENDER_MODEL_VERSION` khi cần.

### Kiểm tra bằng Git Bash ở terminal thứ hai

```bash
curl --fail-with-body http://127.0.0.1:8001/health
curl --fail-with-body http://127.0.0.1:8001/ready

# Đặt ĐÚNG khóa của terminal đang chạy service; không tạo khóa ngẫu nhiên mới ở đây.
# Nếu đã lưu cấu hình vào .env, có thể nạp lại file đó thay cho dòng export này.
export RECOMMENDER_API_KEY='REPLACE_WITH_THE_SAME_KEY_AS_THE_SERVER'

curl --fail-with-body -X POST 'http://127.0.0.1:8001/v1/recommendations' \
  -H "Authorization: Bearer $RECOMMENDER_API_KEY" \
  -H 'Content-Type: application/json' \
  --data '{"user_id":null,"placement":"home","limit":12,"exclude_product_ids":[]}'

# ID bên dưới thuộc dataset demo; với dữ liệu thật, thay bằng product_id trong snapshot.
curl --fail-with-body \
  'http://127.0.0.1:8001/v1/products/00000000-0000-0000-0000-000000000001/similar?limit=20' \
  -H "Authorization: Bearer $RECOMMENDER_API_KEY"
```

Trong Git Bash, dùng `export NAME=value` thay cho `$env:NAME`, và dùng `\` ở cuối dòng
để nối lệnh (không dùng dấu backtick của PowerShell). Không đặt khoảng trắng sau `\`.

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

Cần Docker Desktop đang chạy và bundle đã train/promote trong `artifacts`.
Dừng service Python trước nếu đang dùng cổng 8001. Chạy từ thư mục `ecom-mlops`
trong terminal đã `export RECOMMENDER_API_KEY`:

```bash
docker build -t ecom-recommender .

# pwd -W tạo đường dẫn Windows; MSYS_NO_PATHCONV tránh Git Bash sửa /models.
MSYS_NO_PATHCONV=1 docker run --rm \
  -p 127.0.0.1:8001:8001 \
  --env RECOMMENDER_API_KEY \
  --mount "type=bind,source=$(pwd -W)/artifacts,target=/models,readonly" \
  ecom-recommender
```

Image đã đặt `RECOMMENDER_ARTIFACT_DIR=/models`; không truyền giá trị đường dẫn của
máy host vào biến này trong container. Nếu cần pin version hoặc đổi giới hạn tuổi
model, truyền thêm `--env RECOMMENDER_MODEL_VERSION` hoặc
`--env RECOMMENDER_MAX_MODEL_AGE_HOURS` sau khi export biến tương ứng trên host.

Container runs as a non-root user; mount readable artifacts. The image is serving-only
without optional MLflow dependencies. No root Compose edits are included.

## Tests and operations

Chạy từ thư mục `ecom-mlops` sau khi kích hoạt `.venv` và cài extra `[dev]`:

```bash
uv run --active python -m pytest tests -q
uv run --active python -m ruff check src tests
uv run --active python -m ruff format --check src tests

# Thoát môi trường ảo khi làm việc xong
deactivate
```

### Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `ecom-mlops: command not found` | Kích hoạt lại `source .venv/Scripts/activate` và kiểm tra đã cài `-e '.[dev]'`. Có thể gọi `uv run --python .venv/Scripts/python.exe ecom-mlops --help` mà không cần activate. |
| Không tìm thấy dataset/artifacts | Chạy trong thư mục `ecom-mlops` và kiểm tra `RECOMMENDER_ARTIFACT_DIR=artifacts`. |
| Lỗi cấu hình API key | Đặt `RECOMMENDER_API_KEY` tối thiểu 32 ký tự trước khi serve; `.env` không tự được nạp. |
| Request bị từ chối xác thực | Client phải dùng cùng bearer key với process đang chạy service. |
| `/ready` hoặc ranking trả 503 | Kiểm tra bundle/champion, version được pin, checksum và tuổi snapshot; mặc định model hết hạn sau 168 giờ tính từ snapshot. Snapshot hết hạn cần extract/tạo dataset mới rồi train, promote và restart. |
| Promote bị từ chối do chất lượng | Dữ liệu cần ít nhất 5 user được đánh giá, NDCG dương và không kém popularity; chỉ demo mới dùng `--allow-unvalidated`. |
| Train báo version đã tồn tại | Dùng version mới, không sửa hoặc ghi đè bundle cũ. |
| Extract không kết nối được DB | Kiểm tra PostgreSQL, URL kết nối và quyền SELECT của role đọc. |
| Không bind được cổng 8001 | Dừng process/container đang dùng cổng, hoặc chạy `uv run --active ecom-mlops serve --port 8002` rồi đổi URL kiểm tra. |
| Docker mount sai đường dẫn | Giữ `MSYS_NO_PATHCONV=1`, dùng `$(pwd -W)` và kiểm tra thư mục artifacts đã tồn tại. |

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
