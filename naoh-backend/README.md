# NAOH Backend

FastAPI + PostgreSQL + SQLAlchemy Async + Alembic starter. Python >=3.11.

## Start (Windows Git Bash / PowerShell)

```bash
cp .env.example .env
python -m venv .venv
source .venv/Scripts/activate  # Git Bash; PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
docker compose up -d postgres
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

Endpoints:
- GET `/api/v1/health`: app liveness; no database required
- GET `/api/v1/health/ready`: PostgreSQL check
- GET `/api/v1/products?offset=0&limit=20`: products list
- GET `/api/v1/products/{uuid}`: product details
- POST `/api/v1/products`: sample create (unprotected; DEVELOPMENT ONLY)

## Example product

```json
{"name":"Áo thun NAOH","slug":"ao-thun-naoh","description":"Cotton","price":"199000.00","stock":25}
```

## Checks

```bash
pytest -q
ruff check .
```

## Architecture

- `api`: HTTP endpoints, validation and dependency wiring
- `schemas`: request/response contracts
- `services`: business rules and transaction boundaries
- `repositories`: persistence queries
- `models`: SQLAlchemy ORM entities
- `db`: engine and request-scoped sessions
- `core`: environment settings
- `alembic`: controlled schema migrations

The demo model is intentionally minimal. Real marketplace products must relate to sellers, shops, variants, categories, inventory, images and prices. Implement auth/roles and protect write endpoints before deployment. Keep ML/agent calls in separate integrations when added.
