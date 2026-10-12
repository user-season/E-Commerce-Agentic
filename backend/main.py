import logging
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Depends, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.bootstrap import bootstrap_demo_data
from app.config import settings
from app.db import close_pool, init_pool, install_schema, transaction
from app.dependencies import require_roles
from app.routers import admin, assistants, auth, catalog, customer, seller
from app.utils import json_ready


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("commerce-api")
ops_required = require_roles("admin", "staff")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_pool()
    install_schema()
    if settings.bootstrap_demo_data:
        bootstrap_demo_data()
    logger.info("Commerce API started in %s mode", settings.app_env)
    yield
    close_pool()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Multi-vendor commerce API with RBAC, transactional checkout and operational audit logs.",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Guest-Token", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    started_at = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-Ms"] = f"{(time.perf_counter() - started_at) * 1000:.2f}"
    return response


app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(customer.router)
app.include_router(seller.router)
app.include_router(admin.router)
app.include_router(assistants.router)


@app.get("/health", tags=["System"])
def health():
    with transaction() as cursor:
        cursor.execute("SELECT 1 AS ok")
        database_ok = cursor.fetchone()["ok"] == 1
    return {"status": "ok", "database": "ok" if database_ok else "error", "environment": settings.app_env}


@app.get("/api/dashboard/revenue", tags=["Legacy dashboard"])
def get_revenue_dashboard(
    lookback_days: int = Query(120, ge=1, le=730),
    _user: dict = Depends(ops_required),
):
    interval_str = f"{lookback_days} days"
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT TO_CHAR(DATE(event_time), 'YYYY-MM-DD') AS date,
                   EXTRACT(ISODOW FROM event_time) AS "dayIndex",
                   SUM(total_amount) AS revenue, COUNT(order_id) AS orders,
                   SUM(total_amount * 0.2) AS profit
            FROM clean_transaction_events
            WHERE payment_status = 'success' AND event_time >= NOW() - %s::interval
            GROUP BY DATE(event_time), EXTRACT(ISODOW FROM event_time)
            ORDER BY DATE(event_time)
            """,
            (interval_str,),
        )
        daily = cursor.fetchall()
        cursor.execute(
            """
            SELECT province AS name, SUM(total_amount) AS revenue, COUNT(order_id) AS orders,
                   SUM(total_amount * 0.2) AS profit
            FROM clean_transaction_events
            WHERE payment_status='success' AND event_time >= NOW() - %s::interval
            GROUP BY province ORDER BY revenue DESC
            """,
            (interval_str,),
        )
        regions = cursor.fetchall()
        cursor.execute(
            """
            SELECT category AS name, SUM(total_amount) AS revenue, COUNT(order_id) AS orders,
                   SUM(total_amount * 0.2) AS profit
            FROM clean_transaction_events
            WHERE payment_status='success' AND event_time >= NOW() - %s::interval
            GROUP BY category ORDER BY revenue DESC
            """,
            (interval_str,),
        )
        products = cursor.fetchall()

    return json_ready({
        "daily": daily,
        "by_region": regions,
        "by_product": products,
        "meta": {"source": "PostgreSQL", "revenue_filter": "payment_status = 'success'", "profit_note": "Ước tính theo biên lợi nhuận 20%"},
    })
