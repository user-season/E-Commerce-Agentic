import json
import os
import logging
from pathlib import Path
from typing import Any
from contextlib import asynccontextmanager

import psycopg2
import requests

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
)

from pydantic import BaseModel, Field
from psycopg2.extras import DictCursor, Json
from starlette.responses import Response

from apscheduler.schedulers.background import BackgroundScheduler

from google import genai

from routes.agent import router as agent_router
from routes.commerce_agent import router as commerce_agent_router
from auth import require_ops_user


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("agent-service")


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_LOOKBACK_MINUTES = int(
    os.getenv("AGENT_LOOKBACK_MINUTES", "15")
)

RUNBOOK_PATH = Path(
    os.getenv("RUNBOOK_PATH", "/app/runbook.md")
)

SLACK_WEBHOOK_URL = os.getenv(
    "SLACK_WEBHOOK_URL",
    ""
)

PRODUCER_CONTROL_URL = os.getenv(
    "PRODUCER_CONTROL_URL",
    "http://producer:8020"
).rstrip("/")

GEMINI_API_KEY = os.getenv(
    "GEMINI_API_KEY",
    ""
)

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.1-flash-lite"
)


# ============================================================
# PROMETHEUS METRICS
# ============================================================

INCIDENT_REPORTS_TOTAL = Counter(
    "agent_incident_reports_total",
    "Total number of generated incident reports"
)

ALERTS_RECEIVED_TOTAL = Counter(
    "agent_alerts_received_total",
    "Total alerts received by agent"
)

GEMINI_REQUEST_TOTAL = Counter(
    "agent_gemini_request_total",
    "Total Gemini requests"
)

GEMINI_ERROR_TOTAL = Counter(
    "agent_gemini_error_total",
    "Total Gemini errors"
)

GEMINI_LATENCY = Histogram(
    "agent_gemini_latency_seconds",
    "Gemini request latency"
)

NOTIFICATION_TOTAL = Counter(
    "agent_notification_total",
    "Total notifications sent"
)

NOTIFICATION_ERROR_TOTAL = Counter(
    "agent_notification_error_total",
    "Total notification errors"
)


# ============================================================
# GEMINI CLIENT
# ============================================================

gemini_client = None

if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(
            api_key=GEMINI_API_KEY
        )

        logger.info(
            "Gemini client initialized. Model=%s",
            GEMINI_MODEL
        )

    except Exception as exc:
        logger.exception(
            "Failed to initialize Gemini client: %s",
            exc
        )

else:
    logger.warning(
        "GEMINI_API_KEY is not configured. "
        "Agent will use rule-based analysis."
    )


# ============================================================
# BACKGROUND SCHEDULER
# ============================================================

scheduler = BackgroundScheduler()


def background_polling_task():
    """
    Optional background monitoring.

    Chức năng này vẫn được giữ lại để Agent có thể
    tự phát hiện anomaly từ PostgreSQL.

    Tuy nhiên hệ thống chính vẫn nên sử dụng /alerts
    để nhận cảnh báo từ hệ thống cũ.
    """

    logger.info(
        "Executing background polling..."
    )

    runbook = _read_runbook()

    try:

        with get_connection() as conn:

            evidence = collect_evidence(
                conn,
                DEFAULT_LOOKBACK_MINUTES
            )

            alert = {
                "alert_id": "internal-auto-detection",
                "alert_name": "auto_detection",
                "severity": "unknown",
                "status": "firing",
                "source": "agent-service",
                "message": "Automatic anomaly detection",
                "labels": {},
                "annotations": {},
            }

            incident = build_incident(
                alert,
                evidence,
                runbook
            )

            if incident["severity"] != "low":

                logger.warning(
                    "Anomaly detected: %s",
                    incident["alert_type"]
                )

                incident["id"] = insert_incident_report(
                    conn,
                    incident
                )

                INCIDENT_REPORTS_TOTAL.inc()

                send_notification(
                    incident
                )

    except Exception as exc:

        logger.exception(
            "Background polling failed: %s",
            exc
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("ENABLE_BACKGROUND_POLLING", "false").lower() == "true":
        scheduler.add_job(
            background_polling_task,
            "interval",
            minutes=max(1, int(os.getenv("POLLING_INTERVAL_MINUTES", "5"))),
            id="operations-agent-polling",
            replace_existing=True,
        )
        scheduler.start()

    logger.info(
        "Agent Service started"
    )

    yield

    if scheduler.running:
        scheduler.shutdown()

    logger.info(
        "Agent Service stopped"
    )


# ============================================================
# FASTAPI
# ============================================================

app = FastAPI(
    title="Incident Agent Service",
    version="2.0.0",
    lifespan=lifespan
)



app.include_router(agent_router)
app.include_router(commerce_agent_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ALLOW_ORIGINS",
        "*"
    ).split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# PYDANTIC MODELS
# ============================================================

class LegacyAlert(BaseModel):

    alert_id: str = Field(
        ...,
        description="ID của alert từ hệ thống cũ"
    )

    alert_name: str = Field(
        ...,
        description="Tên alert"
    )

    severity: str = "unknown"

    status: str = "firing"

    timestamp: str | None = None

    source: str = "legacy-system"

    message: str = ""

    labels: dict[str, Any] = {}

    annotations: dict[str, Any] = {}


class AnalyzeRequest(BaseModel):

    alert_type: str = "auto"

    lookback_minutes: int = DEFAULT_LOOKBACK_MINUTES


class ScenarioRequest(BaseModel):

    mode: str


# ============================================================
# DATABASE
# ============================================================

def get_connection():

    return psycopg2.connect(

        host=os.getenv(
            "POSTGRES_HOST",
            "localhost"
        ),

        port=os.getenv(
            "POSTGRES_PORT",
            "5432"
        ),

        dbname=os.getenv(
            "POSTGRES_DB",
            "ecommerce_streaming"
        ),

        user=os.getenv(
            "POSTGRES_USER",
            "app"
        ),

        password=os.getenv(
            "POSTGRES_PASSWORD",
            "app"
        ),
    )


# ============================================================
# RUNBOOK
# ============================================================

def _read_runbook() -> str:

    try:

        if not RUNBOOK_PATH.exists():

            logger.warning(
                "Runbook not found: %s",
                RUNBOOK_PATH
            )

            return ""

        return RUNBOOK_PATH.read_text(
            encoding="utf-8"
        )

    except Exception as exc:

        logger.exception(
            "Failed to read runbook: %s",
            exc
        )

        return ""


# ============================================================
# DATABASE HELPER
# ============================================================

def _fetch_one(
    cur,
    query: str,
    params: tuple[Any, ...]
) -> dict[str, Any]:

    cur.execute(
        query,
        params
    )

    row = cur.fetchone()

    return dict(row) if row else {}


# ============================================================
# COLLECT EVIDENCE
# ============================================================

def collect_evidence(
    conn,
    lookback_minutes: int
) -> dict[str, Any]:

    with conn.cursor(
        cursor_factory=DictCursor
    ) as cur:

        # ----------------------------------------------------
        # PAYMENT
        # ----------------------------------------------------

        payment = _fetch_one(
            cur,
            """
            SELECT
                COUNT(*)::INT AS total_transactions,

                COUNT(*) FILTER (
                    WHERE payment_status = 'failed'
                )::INT AS failed_transactions,

                COALESCE(
                    COUNT(*) FILTER (
                        WHERE payment_status = 'failed'
                    )::NUMERIC
                    /
                    NULLIF(COUNT(*), 0),
                    0
                )::FLOAT AS payment_failed_rate

            FROM clean_transaction_events

            WHERE processed_at >=
                NOW() -
                (%s * INTERVAL '1 minute')
            """,
            (lookback_minutes,)
        )

        # ----------------------------------------------------
        # FAILED PAYMENT BY METHOD
        # ----------------------------------------------------

        cur.execute(
            """
            SELECT
                payment_method,
                COUNT(*)::INT AS failed_count

            FROM clean_transaction_events

            WHERE processed_at >=
                NOW() -
                (%s * INTERVAL '1 minute')

            AND payment_status = 'failed'

            GROUP BY payment_method

            ORDER BY failed_count DESC

            LIMIT 5
            """,
            (lookback_minutes,)
        )

        failed_by_method = [
            dict(row)
            for row in cur.fetchall()
        ]

        # ----------------------------------------------------
        # INVALID EVENTS
        # ----------------------------------------------------

        cur.execute(
            """
            SELECT
                error_type,
                COUNT(*)::INT AS invalid_count

            FROM invalid_transaction_events

            WHERE created_at >=
                NOW() -
                (%s * INTERVAL '1 minute')

            GROUP BY error_type

            ORDER BY invalid_count DESC

            LIMIT 5
            """,
            (lookback_minutes,)
        )

        invalid_by_error = [
            dict(row)
            for row in cur.fetchall()
        ]

        # ----------------------------------------------------
        # PREDICTION
        # ----------------------------------------------------

        prediction = _fetch_one(
            cur,
            """
            SELECT
                COUNT(*)::INT
                    AS total_predictions,

                COUNT(*) FILTER (
                    WHERE risk_level = 'high'
                )::INT
                    AS high_risk_predictions,

                COALESCE(
                    COUNT(*) FILTER (
                        WHERE risk_level = 'high'
                    )::NUMERIC
                    /
                    NULLIF(COUNT(*), 0),
                    0
                )::FLOAT
                    AS high_risk_rate,

                COALESCE(
                    AVG(risk_score),
                    0
                )::FLOAT
                    AS average_risk_score

            FROM transaction_predictions

            WHERE predicted_at >=
                NOW() -
                (%s * INTERVAL '1 minute')
            """,
            (lookback_minutes,)
        )

    return {

        "lookback_minutes":
            lookback_minutes,

        "payment":
            payment,

        "failed_by_payment_method":
            failed_by_method,

        "invalid_by_error_type":
            invalid_by_error,

        "prediction":
            prediction,
    }


# ============================================================
# RULE BASED ANALYSIS
# ============================================================

def rule_based_analysis(
    alert: dict[str, Any],
    evidence: dict[str, Any]
) -> tuple[str, str, str]:

    payment = evidence["payment"]

    prediction = evidence["prediction"]

    invalid_by_error = (
        evidence["invalid_by_error_type"]
    )

    failed_by_method = (
        evidence["failed_by_payment_method"]
    )

    failed_rate = float(
        payment.get(
            "payment_failed_rate",
            0
        )
    )

    high_risk_rate = float(
        prediction.get(
            "high_risk_rate",
            0
        )
    )

    invalid_count = sum(
        row["invalid_count"]
        for row in invalid_by_error
    )

    severity = "low"

    cause = (
        "Chưa đủ bằng chứng để xác định "
        "nguyên nhân chính."
    )

    recommendation = (
        "Tiếp tục theo dõi các metrics."
    )

    # --------------------------------------------------------
    # PAYMENT FAILURE
    # --------------------------------------------------------

    if failed_rate >= 0.20:

        severity = "high"

        top_method = (
            failed_by_method[0]["payment_method"]
            if failed_by_method
            else "unknown"
        )

        cause = (
            f"Tỷ lệ thanh toán thất bại tăng "
            f"lên {failed_rate:.1%}, "
            f"tập trung ở phương thức "
            f"{top_method}."
        )

        recommendation = (
            "Kiểm tra payment gateway, "
            "callback và payment provider "
            f"đối với {top_method}."
        )

    # --------------------------------------------------------
    # INVALID EVENT
    # --------------------------------------------------------

    elif invalid_count >= 100:

        severity = "high"

        top_error = (
            invalid_by_error[0]["error_type"]
            if invalid_by_error
            else "unknown"
        )

        cause = (
            f"Số lượng invalid event tăng "
            f"mạnh lên {invalid_count}, "
            f"lỗi phổ biến nhất là "
            f"{top_error}."
        )

        recommendation = (
            "Kiểm tra schema của producer "
            "và payload gần nhất."
        )

    # --------------------------------------------------------
    # HIGH RISK PREDICTION
    # --------------------------------------------------------

    elif high_risk_rate >= 0.25:

        severity = "medium"

        cause = (
            f"Tỷ lệ transaction có risk level "
            f"high tăng lên {high_risk_rate:.1%}."
        )

        recommendation = (
            "Kiểm tra data drift và so sánh "
            "prediction với failure thực tế."
        )

    # --------------------------------------------------------
    # Nếu alert từ legacy có severity cao
    # --------------------------------------------------------

    external_severity = str(
        alert.get(
            "severity",
            ""
        )
    ).lower()

    if external_severity in (
        "critical",
        "high"
    ):

        if severity == "low":
            severity = "high"

    return (
        severity,
        cause,
        recommendation
    )


# ============================================================
# GEMINI ANALYSIS
# ============================================================

def analyze_with_gemini(
    alert: dict[str, Any],
    evidence: dict[str, Any],
    runbook: str,
    rule_based_cause: str,
    rule_based_recommendation: str
) -> dict[str, Any]:

    # --------------------------------------------------------
    # FALLBACK
    # --------------------------------------------------------

    if gemini_client is None:

        logger.warning(
            "Gemini unavailable. "
            "Using rule-based analysis."
        )

        return {

            "cause":
                rule_based_cause,

            "recommendation":
                rule_based_recommendation,

            "confidence":
                "low",

            "source":
                "rule-based"
        }

    # --------------------------------------------------------
    # PROMPT
    # --------------------------------------------------------

    prompt = f"""
Bạn là một Senior Site Reliability Engineer
và Incident Response Agent.

Nhiệm vụ của bạn là phân tích một cảnh báo
từ hệ thống monitoring cũ.

Bạn phải kết hợp:

1. Alert từ hệ thống cũ.
2. Evidence từ PostgreSQL.
3. Rule-based analysis.
4. Runbook.

Mục tiêu:

- Xác định nguyên nhân có khả năng cao nhất.
- Phân biệt nguyên nhân với triệu chứng.
- Đưa ra recommendation có thể thực hiện.
- Không được bịa dữ liệu.
- Chỉ sử dụng thông tin có trong input.
- Nếu evidence chưa đủ, phải nói rõ.
- Không tự ý đề xuất hành động nguy hiểm
  như xóa database hoặc xóa dữ liệu.
- Không được coi prediction của ML là sự thật tuyệt đối.
- Nếu alert và evidence mâu thuẫn,
  phải chỉ ra sự mâu thuẫn đó.

==================================================
LEGACY ALERT
==================================================

{json.dumps(
    alert,
    ensure_ascii=False,
    indent=2,
    default=str
)}

==================================================
EVIDENCE
==================================================

{json.dumps(
    evidence,
    ensure_ascii=False,
    indent=2,
    default=str
)}

==================================================
RULE-BASED ANALYSIS
==================================================

Cause:

{rule_based_cause}

Recommendation:

{rule_based_recommendation}

==================================================
RUNBOOK
==================================================

{runbook}

==================================================
OUTPUT
==================================================

Hãy trả về JSON với chính xác các field:

{{
    "cause": "...",
    "recommendation": "...",
    "confidence": "low|medium|high",
    "reasoning": "..."
}}

Trong reasoning hãy giải thích ngắn gọn
evidence nào dẫn đến kết luận.

Không tạo field khác.
"""

    # --------------------------------------------------------
    # CALL GEMINI
    # --------------------------------------------------------

    import time

    started_at = time.time()

    GEMINI_REQUEST_TOTAL.inc()

    try:

        response = gemini_client.models.generate_content(

            model=GEMINI_MODEL,

            contents=prompt,

            config={
                "response_mime_type":
                    "application/json"
            }
        )

        GEMINI_LATENCY.observe(
            time.time() - started_at
        )

        text = response.text.strip()

        logger.info(
            "Gemini response received"
        )

        # ----------------------------------------------------
        # PARSE JSON
        # ----------------------------------------------------

        result = json.loads(text)

        cause = result.get(
            "cause",
            rule_based_cause
        )

        recommendation = result.get(
            "recommendation",
            rule_based_recommendation
        )

        confidence = result.get(
            "confidence",
            "low"
        )

        reasoning = result.get(
            "reasoning",
            ""
        )

        if confidence not in (
            "low",
            "medium",
            "high"
        ):
            confidence = "low"

        return {

            "cause":
                cause,

            "recommendation":
                recommendation,

            "confidence":
                confidence,

            "reasoning":
                reasoning,

            "source":
                "gemini"
        }

    except Exception as exc:

        GEMINI_ERROR_TOTAL.inc()

        GEMINI_LATENCY.observe(
            time.time() - started_at
        )

        logger.exception(
            "Gemini analysis failed: %s",
            exc
        )

        # ----------------------------------------------------
        # FALLBACK
        # ----------------------------------------------------

        return {

            "cause":
                rule_based_cause,

            "recommendation":
                rule_based_recommendation,

            "confidence":
                "low",

            "reasoning":
                "Gemini failed; "
                "fallback to rule-based analysis.",

            "source":
                "rule-based-fallback"
        }


# ============================================================
# BUILD INCIDENT
# ============================================================

def build_incident(
    alert: dict[str, Any],
    evidence: dict[str, Any],
    runbook: str
) -> dict[str, Any]:

    (
        severity,
        rule_cause,
        rule_recommendation
    ) = rule_based_analysis(
        alert,
        evidence
    )

    # --------------------------------------------------------
    # GEMINI
    # --------------------------------------------------------

    ai_result = analyze_with_gemini(

        alert=alert,

        evidence=evidence,

        runbook=runbook,

        rule_based_cause=
            rule_cause,

        rule_based_recommendation=
            rule_recommendation
    )

    payment = evidence["payment"]

    prediction = evidence["prediction"]

    invalid_by_error = (
        evidence["invalid_by_error_type"]
    )

    failed_rate = float(
        payment.get(
            "payment_failed_rate",
            0
        )
    )

    high_risk_rate = float(
        prediction.get(
            "high_risk_rate",
            0
        )
    )

    invalid_count = sum(
        row["invalid_count"]
        for row in invalid_by_error
    )

    summary = (

        f"Legacy alert: "
        f"{alert.get('alert_name')} | "

        f"Severity: "
        f"{severity} | "

        f"Payment failure: "
        f"{failed_rate:.1%} | "

        f"Invalid events: "
        f"{invalid_count} | "

        f"High risk: "
        f"{high_risk_rate:.1%}"
    )

    return {

        "alert_type":
            alert.get(
                "alert_name",
                "unknown"
            ),

        "severity":
            severity,

        "summary":
            summary,

        "suspected_cause":
            ai_result["cause"],

        "recommendation":
            ai_result["recommendation"],

        "ai_confidence":
            ai_result["confidence"],

        "ai_reasoning":
            ai_result.get(
                "reasoning",
                ""
            ),

        "ai_source":
            ai_result.get(
                "source",
                "unknown"
            ),

        "external_alert":
            alert,

        "evidence":
            evidence
    }


# ============================================================
# INSERT INCIDENT
# ============================================================

def insert_incident_report(
    conn,
    incident: dict[str, Any]
) -> int:

    with conn.cursor() as cur:

        cur.execute(
            """
            INSERT INTO incident_reports(
                alert_type,
                severity,
                summary,
                suspected_cause,
                recommendation,
                evidence
            )
            VALUES (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )
            RETURNING id
            """,

            (
                incident["alert_type"],

                incident["severity"],

                incident["summary"],

                incident["suspected_cause"],

                incident["recommendation"],

                Json({
                    "external_alert":
                        incident.get(
                            "external_alert"
                        ),

                    "evidence":
                        incident.get(
                            "evidence"
                        ),

                    "ai_confidence":
                        incident.get(
                            "ai_confidence"
                        ),

                    "ai_reasoning":
                        incident.get(
                            "ai_reasoning"
                        ),

                    "ai_source":
                        incident.get(
                            "ai_source"
                        ),
                })
            )
        )

        report_id = cur.fetchone()[0]

        conn.commit()

        return report_id


# ============================================================
# SLACK
# ============================================================

def send_notification(
    incident: dict[str, Any]
):

    if not SLACK_WEBHOOK_URL:

        logger.warning(
            "SLACK_WEBHOOK_URL not configured."
        )

        return

    try:

        payload = {

            "text":
                f"🚨 *INCIDENT ALERT*\n\n"

                f"*Severity:* "
                f"{incident['severity'].upper()}\n"

                f"*Alert:* "
                f"{incident['alert_type']}\n"

                f"*Summary:* "
                f"{incident['summary']}\n\n"

                f"*AI Cause:*\n"
                f"{incident['suspected_cause']}\n\n"

                f"*Recommendation:*\n"
                f"{incident['recommendation']}\n\n"

                f"*Confidence:* "
                f"{incident.get('ai_confidence', 'unknown')}\n"

                f"*AI Source:* "
                f"{incident.get('ai_source', 'unknown')}"
        }

        response = requests.post(

            SLACK_WEBHOOK_URL,

            json=payload,

            timeout=5
        )

        response.raise_for_status()

        NOTIFICATION_TOTAL.inc()

        logger.info(
            "Slack notification sent"
        )

    except Exception as exc:

        NOTIFICATION_ERROR_TOTAL.inc()

        logger.exception(
            "Slack notification failed: %s",
            exc
        )


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
def health():

    database_status = "unknown"

    try:

        with get_connection() as conn:

            with conn.cursor() as cur:

                cur.execute(
                    "SELECT 1"
                )

                cur.fetchone()

                database_status = "ok"

    except Exception:

        database_status = "error"

    return {

        "status": "ok",

        "database":
            database_status,

        "gemini":
            "configured"
            if gemini_client
            else "not_configured",

        "gemini_model":
            GEMINI_MODEL,

        "slack":
            "configured"
            if SLACK_WEBHOOK_URL
            else "not_configured"
    }


# ============================================================
# PROMETHEUS
# ============================================================

@app.get("/metrics")
def metrics():

    return Response(

        generate_latest(),

        media_type=
            "text/plain; version=0.0.4"
    )


# ============================================================
# RECEIVE LEGACY ALERT
# ============================================================

@app.post("/alerts")
def receive_alert(
    alert: LegacyAlert
) -> dict[str, Any]:

    ALERTS_RECEIVED_TOTAL.inc()

    alert_data = alert.model_dump()

    logger.warning(
        "Received legacy alert: %s",
        json.dumps(
            alert_data,
            ensure_ascii=False
        )
    )

    runbook = _read_runbook()

    try:

        with get_connection() as conn:

            # ------------------------------------------------
            # COLLECT DATABASE EVIDENCE
            # ------------------------------------------------

            evidence = collect_evidence(
                conn,
                DEFAULT_LOOKBACK_MINUTES
            )

            # ------------------------------------------------
            # BUILD INCIDENT
            # ------------------------------------------------

            incident = build_incident(

                alert=
                    alert_data,

                evidence=
                    evidence,

                runbook=
                    runbook
            )

            # ------------------------------------------------
            # SAVE
            # ------------------------------------------------

            incident["id"] = (
                insert_incident_report(
                    conn,
                    incident
                )
            )

        INCIDENT_REPORTS_TOTAL.inc()

        # ----------------------------------------------------
        # NOTIFY
        # ----------------------------------------------------

        send_notification(
            incident
        )

        return {

            "status":
                "processed",

            "incident_id":
                incident["id"],

            "alert_id":
                alert.alert_id,

            "alert_name":
                alert.alert_name,

            "severity":
                incident["severity"],

            "analysis": {

                "cause":
                    incident[
                        "suspected_cause"
                    ],

                "recommendation":
                    incident[
                        "recommendation"
                    ],

                "confidence":
                    incident[
                        "ai_confidence"
                    ],

                "source":
                    incident[
                        "ai_source"
                    ]
            }
        }

    except Exception as exc:

        logger.exception(
            "Failed to process alert: %s",
            exc
        )

        return {

            "status":
                "error",

            "message":
                str(exc)
        }


@app.post("/alerts/prometheus")
def receive_prometheus_alert(
    payload: dict[str, Any]
) -> dict[str, Any]:

    alerts = payload.get(
        "alerts",
        []
    )

    processed = []

    for item in alerts:

        if item.get("status") != "firing":
            continue

        labels = item.get(
            "labels",
            {}
        )

        annotations = item.get(
            "annotations",
            {}
        )

        alert_name = labels.get(
            "alertname",
            "prometheus_alert"
        )

        message = (
            annotations.get("summary")
            or annotations.get("description")
            or alert_name
        )

        legacy_alert = LegacyAlert(
            alert_id=item.get(
                "fingerprint",
                f"prometheus-{alert_name}"
            ),
            alert_name=alert_name,
            severity=labels.get(
                "severity",
                "unknown"
            ),
            status=item.get(
                "status",
                "firing"
            ),
            timestamp=item.get(
                "startsAt"
            ),
            source="prometheus-alertmanager",
            message=message,
            labels=labels,
            annotations={
                **annotations,
                "generatorURL":
                    item.get("generatorURL", ""),
            },
        )

        processed.append(
            receive_alert(
                legacy_alert
            )
        )

    return {

        "status":
            "processed",

        "received":
            len(alerts),

        "processed":
            len(processed),

        "items":
            processed
    }


# ============================================================
# MANUAL ANALYZE
# ============================================================

@app.post("/analyze")
def analyze(
    request: AnalyzeRequest,
    _user: dict = Depends(require_ops_user)
) -> dict[str, Any]:

    runbook = _read_runbook()

    alert = {

        "alert_id":
            "manual-analysis",

        "alert_name":
            request.alert_type,

        "severity":
            "unknown",

        "status":
            "firing",

        "timestamp":
            None,

        "source":
            "manual",

        "message":
            "Manual analysis request",

        "labels":
            {},

        "annotations":
            {}
    }

    with get_connection() as conn:

        evidence = collect_evidence(

            conn,

            request.lookback_minutes
        )

        incident = build_incident(

            alert,

            evidence,

            runbook
        )

        incident["id"] = (
            insert_incident_report(
                conn,
                incident
            )
        )

    INCIDENT_REPORTS_TOTAL.inc()

    send_notification(
        incident
    )

    return incident


# ============================================================
# SNAPSHOT
# ============================================================

@app.get("/snapshot")
def snapshot(
    lookback_minutes:
        int = DEFAULT_LOOKBACK_MINUTES,
    _user: dict = Depends(require_ops_user)
):

    runbook = _read_runbook()

    alert = {

        "alert_id":
            "snapshot",

        "alert_name":
            "snapshot",

        "severity":
            "unknown",

        "status":
            "unknown",

        "source":
            "agent-service",

        "message":
            "",

        "labels":
            {},

        "annotations":
            {}
    }

    with get_connection() as conn:

        evidence = collect_evidence(

            conn,

            lookback_minutes
        )

        incident = build_incident(

            alert,

            evidence,

            runbook
        )

    return {

        "evidence":
            evidence,

        "assessment":
            incident
    }


# ============================================================
# REPORTS
# ============================================================

def fetch_incident_reports(
    conn,
    limit: int
) -> list[dict[str, Any]]:

    with conn.cursor(
        cursor_factory=DictCursor
    ) as cur:

        cur.execute(
            """
            SELECT
                id,
                alert_type,
                severity,
                summary,
                suspected_cause,
                recommendation,
                evidence,
                created_at

            FROM incident_reports

            ORDER BY created_at DESC

            LIMIT %s
            """,
            (limit,)
        )

        reports = []

        for row in cur.fetchall():

            report = dict(row)

            report["created_at"] = (
                report["created_at"].isoformat()
            )

            reports.append(
                report
            )

        return reports


@app.get("/reports")
def reports(
    limit: int = 20,
    _user: dict = Depends(require_ops_user)
):

    safe_limit = max(
        1,
        min(limit, 100)
    )

    with get_connection() as conn:

        items = fetch_incident_reports(
            conn,
            safe_limit
        )

    return {

        "items":
            items,

        "count":
            len(items)
    }


# ============================================================
# OPERATIONS AND DATA QUALITY
# ============================================================

def _clamp_positive_int(
    value: int,
    default: int,
    maximum: int
) -> int:

    if value is None:
        return default

    return max(
        1,
        min(int(value), maximum)
    )


def fetch_operations_overview(
    conn,
    lookback_minutes: int
) -> dict[str, Any]:

    safe_lookback = _clamp_positive_int(
        lookback_minutes,
        DEFAULT_LOOKBACK_MINUTES,
        1440
    )

    with conn.cursor(
        cursor_factory=DictCursor
    ) as cur:

        cur.execute(
            """
            WITH raw_window AS (
                SELECT COUNT(*)::INT AS raw_events
                FROM raw_transaction_events
                WHERE received_at >= NOW() - (%s * INTERVAL '1 minute')
            ),
            clean_window AS (
                SELECT
                    COUNT(*)::INT AS clean_events,
                    COUNT(*) FILTER (
                        WHERE payment_status = 'success'
                    )::INT AS successful_payments,
                    COUNT(*) FILTER (
                        WHERE payment_status = 'failed'
                    )::INT AS failed_payments,
                    COALESCE(SUM(total_amount) FILTER (
                        WHERE payment_status = 'success'
                    ), 0)::FLOAT AS successful_revenue,
                    MAX(processed_at) AS last_processed_at
                FROM clean_transaction_events
                WHERE processed_at >= NOW() - (%s * INTERVAL '1 minute')
            ),
            invalid_window AS (
                SELECT COUNT(*)::INT AS invalid_events
                FROM invalid_transaction_events
                WHERE created_at >= NOW() - (%s * INTERVAL '1 minute')
            ),
            prediction_window AS (
                SELECT
                    COUNT(*)::INT AS predictions,
                    COUNT(*) FILTER (
                        WHERE risk_level = 'high'
                    )::INT AS high_risk_predictions,
                    AVG(risk_score)::FLOAT AS average_risk_score
                FROM transaction_predictions
                WHERE predicted_at >= NOW() - (%s * INTERVAL '1 minute')
            ),
            report_window AS (
                SELECT COUNT(*)::INT AS incident_reports
                FROM incident_reports
                WHERE created_at >= NOW() - (%s * INTERVAL '1 minute')
            )
            SELECT *
            FROM raw_window,
                 clean_window,
                 invalid_window,
                 prediction_window,
                 report_window
            """,
            (
                safe_lookback,
                safe_lookback,
                safe_lookback,
                safe_lookback,
                safe_lookback
            )
        )

        row = dict(cur.fetchone())

    raw_events = int(row.get("raw_events") or 0)
    clean_events = int(row.get("clean_events") or 0)
    invalid_events = int(row.get("invalid_events") or 0)
    predictions = int(row.get("predictions") or 0)
    failed_payments = int(row.get("failed_payments") or 0)
    high_risk_predictions = int(row.get("high_risk_predictions") or 0)

    return {

        "lookback_minutes":
            safe_lookback,

        "pipeline": {

            "raw_events":
                raw_events,

            "clean_events":
                clean_events,

            "invalid_events":
                invalid_events,

            "predictions":
                predictions,

            "incident_reports":
                int(row.get("incident_reports") or 0),

            "last_processed_at":
                row["last_processed_at"].isoformat()
                if row.get("last_processed_at")
                else None
        },

        "business": {

            "successful_payments":
                int(row.get("successful_payments") or 0),

            "failed_payments":
                failed_payments,

            "payment_failed_rate":
                failed_payments / clean_events
                if clean_events
                else 0,

            "successful_revenue":
                float(row.get("successful_revenue") or 0)
        },

        "quality": {

            "invalid_rate":
                invalid_events / raw_events
                if raw_events
                else 0,

            "prediction_coverage":
                predictions / clean_events
                if clean_events
                else 0,

            "high_risk_rate":
                high_risk_predictions / predictions
                if predictions
                else 0,

            "average_risk_score":
                float(row.get("average_risk_score") or 0)
        }
    }


def fetch_data_quality_summary(
    conn,
    lookback_minutes: int,
    limit: int
) -> dict[str, Any]:

    safe_lookback = _clamp_positive_int(
        lookback_minutes,
        DEFAULT_LOOKBACK_MINUTES,
        1440
    )

    safe_limit = _clamp_positive_int(
        limit,
        10,
        50
    )

    with conn.cursor(
        cursor_factory=DictCursor
    ) as cur:

        summary = _fetch_one(
            cur,
            """
            WITH raw_window AS (
                SELECT COUNT(*)::INT AS raw_events
                FROM raw_transaction_events
                WHERE received_at >= NOW() - (%s * INTERVAL '1 minute')
            ),
            invalid_window AS (
                SELECT
                    COUNT(*)::INT AS invalid_events,
                    COUNT(*) FILTER (
                        WHERE error_type = 'duplicate_event'
                    )::INT AS duplicate_events,
                    COUNT(*) FILTER (
                        WHERE error_type = 'late_event'
                    )::INT AS late_events
                FROM invalid_transaction_events
                WHERE created_at >= NOW() - (%s * INTERVAL '1 minute')
            )
            SELECT *
            FROM raw_window,
                 invalid_window
            """,
            (
                safe_lookback,
                safe_lookback
            )
        )

        cur.execute(
            """
            SELECT
                error_type,
                COUNT(*)::INT AS count,
                MAX(created_at) AS last_seen_at
            FROM invalid_transaction_events
            WHERE created_at >= NOW() - (%s * INTERVAL '1 minute')
            GROUP BY error_type
            ORDER BY count DESC, error_type ASC
            LIMIT %s
            """,
            (
                safe_lookback,
                safe_limit
            )
        )

        error_breakdown = []

        for row in cur.fetchall():

            item = dict(row)

            item["last_seen_at"] = (
                item["last_seen_at"].isoformat()
                if item.get("last_seen_at")
                else None
            )

            error_breakdown.append(item)

    raw_events = int(summary.get("raw_events") or 0)
    invalid_events = int(summary.get("invalid_events") or 0)

    return {

        "lookback_minutes":
            safe_lookback,

        "raw_events":
            raw_events,

        "invalid_events":
            invalid_events,

        "invalid_rate":
            invalid_events / raw_events
            if raw_events
            else 0,

        "duplicate_events":
            int(summary.get("duplicate_events") or 0),

        "late_events":
            int(summary.get("late_events") or 0),

        "error_breakdown":
            error_breakdown
    }


@app.get("/operations/overview")
def operations_overview(
    lookback_minutes: int = DEFAULT_LOOKBACK_MINUTES,
    _user: dict = Depends(require_ops_user)
):

    with get_connection() as conn:

        return fetch_operations_overview(
            conn,
            lookback_minutes
        )


@app.get("/quality/summary")
def data_quality_summary(
    lookback_minutes: int = DEFAULT_LOOKBACK_MINUTES,
    limit: int = 10,
    _user: dict = Depends(require_ops_user)
):

    with get_connection() as conn:

        return fetch_data_quality_summary(
            conn,
            lookback_minutes,
            limit
        )


# ============================================================
# REVENUE DASHBOARD
# ============================================================

CATEGORY_MARGIN_SQL = """
CASE
    WHEN category = 'electronics' THEN 0.18
    WHEN category = 'fashion' THEN 0.42
    WHEN category = 'beauty' THEN 0.48
    WHEN category = 'books' THEN 0.30
    WHEN category = 'home' THEN 0.34
    WHEN category = 'sports' THEN 0.36
    WHEN category = 'food' THEN 0.22
    ELSE 0.25
END
"""


def fetch_revenue_dashboard(
    conn,
    lookback_days: int
) -> dict[str, Any]:

    safe_days = max(
        1,
        min(lookback_days, 365)
    )

    with conn.cursor(
        cursor_factory=DictCursor
    ) as cur:

        cur.execute(
            f"""
            WITH bounds AS (
                SELECT
                    CURRENT_DATE
                        - ((%s - 1) * INTERVAL '1 day')
                        AS start_date,
                    CURRENT_DATE AS end_date
            ),
            first_sale AS (
                SELECT
                    MIN(c.event_time::DATE) AS first_day
                FROM clean_transaction_events c
                CROSS JOIN bounds b
                WHERE c.payment_status = 'success'
                    AND c.event_time >= b.start_date
                    AND c.event_time <
                        b.end_date + INTERVAL '1 day'
            ),
            days AS (
                SELECT
                    GENERATE_SERIES(
                        first_day,
                        bounds.end_date,
                        INTERVAL '1 day'
                    )::DATE AS day
                FROM bounds
                CROSS JOIN first_sale
                WHERE first_day IS NOT NULL
            ),
            sales AS (
                SELECT
                    c.event_time::DATE AS day,
                    COUNT(DISTINCT c.order_id)::INT AS orders,
                    COALESCE(SUM(c.total_amount), 0)::FLOAT
                        AS revenue,
                    COALESCE(
                        SUM(c.total_amount * ({CATEGORY_MARGIN_SQL})),
                        0
                    )::FLOAT AS profit
                FROM clean_transaction_events c
                CROSS JOIN bounds b
                WHERE c.payment_status = 'success'
                    AND c.event_time >= b.start_date
                    AND c.event_time <
                        b.end_date + INTERVAL '1 day'
                GROUP BY c.event_time::DATE
            )
            SELECT
                TO_CHAR(d.day, 'YYYY-MM-DD') AS date,
                (
                    ROW_NUMBER() OVER (ORDER BY d.day) - 1
                )::INT AS "dayIndex",
                COALESCE(s.revenue, 0)::FLOAT AS revenue,
                COALESCE(s.orders, 0)::INT AS orders,
                COALESCE(s.profit, 0)::FLOAT AS profit
            FROM days d
            LEFT JOIN sales s
                ON s.day = d.day
            ORDER BY d.day
            """,
            (safe_days,)
        )

        daily = [
            dict(row)
            for row in cur.fetchall()
        ]

        cur.execute(
            f"""
            WITH bounds AS (
                SELECT
                    CURRENT_DATE
                        - ((%s - 1) * INTERVAL '1 day')
                        AS start_date,
                    CURRENT_DATE AS end_date
            )
            SELECT
                COALESCE(NULLIF(c.province, ''), 'Unknown')
                    AS name,
                COUNT(DISTINCT c.order_id)::INT AS orders,
                COALESCE(SUM(c.total_amount), 0)::FLOAT
                    AS revenue,
                COALESCE(
                    SUM(c.total_amount * ({CATEGORY_MARGIN_SQL})),
                    0
                )::FLOAT AS profit
            FROM clean_transaction_events c
            CROSS JOIN bounds b
            WHERE c.payment_status = 'success'
                AND c.event_time >= b.start_date
                AND c.event_time <
                    b.end_date + INTERVAL '1 day'
            GROUP BY 1
            ORDER BY revenue DESC
            LIMIT 10
            """,
            (safe_days,)
        )

        by_region = [
            dict(row)
            for row in cur.fetchall()
        ]

        cur.execute(
            f"""
            WITH bounds AS (
                SELECT
                    CURRENT_DATE
                        - ((%s - 1) * INTERVAL '1 day')
                        AS start_date,
                    CURRENT_DATE AS end_date
            )
            SELECT
                COALESCE(NULLIF(c.category, ''), 'uncategorized')
                    AS name,
                COUNT(DISTINCT c.order_id)::INT AS orders,
                COALESCE(SUM(c.total_amount), 0)::FLOAT
                    AS revenue,
                COALESCE(
                    SUM(c.total_amount * ({CATEGORY_MARGIN_SQL})),
                    0
                )::FLOAT AS profit
            FROM clean_transaction_events c
            CROSS JOIN bounds b
            WHERE c.payment_status = 'success'
                AND c.event_time >= b.start_date
                AND c.event_time <
                    b.end_date + INTERVAL '1 day'
            GROUP BY 1
            ORDER BY revenue DESC
            LIMIT 10
            """,
            (safe_days,)
        )

        by_product = [
            dict(row)
            for row in cur.fetchall()
        ]

    return {

        "daily":
            daily,

        "by_region":
            by_region,

        "by_product":
            by_product,

        "meta": {

            "lookback_days":
                safe_days,

            "source":
                "postgres.clean_transaction_events",

            "revenue_filter":
                "payment_status = 'success'",

            "profit_note":
                "Estimated by category margin because the source table does not store landed cost."
        }
    }


@app.get("/dashboard/revenue")
def revenue_dashboard(
    lookback_days: int = 30,
    _user: dict = Depends(require_ops_user)
):

    with get_connection() as conn:

        return fetch_revenue_dashboard(
            conn,
            lookback_days
        )


# ============================================================
# DEMO HELPERS
# ============================================================

@app.get("/demo/scenario")
def demo_scenario_status(
    _user: dict = Depends(require_ops_user)
):

    try:

        response = requests.get(
            f"{PRODUCER_CONTROL_URL}/scenario",
            timeout=5
        )

        response.raise_for_status()

        return response.json()

    except Exception as exc:

        logger.exception(
            "Failed to read producer scenario: %s",
            exc
        )

        return {

            "status":
                "error",

            "message":
                str(exc)
        }


@app.post("/demo/scenario")
def demo_scenario(
    request: ScenarioRequest,
    _user: dict = Depends(require_ops_user)
):

    try:

        response = requests.post(
            f"{PRODUCER_CONTROL_URL}/scenario",
            json={
                "mode":
                    request.mode
            },
            timeout=5
        )

        response.raise_for_status()

        return response.json()

    except Exception as exc:

        logger.exception(
            "Failed to update producer scenario: %s",
            exc
        )

        return {

            "status":
                "error",

            "message":
                str(exc)
        }


@app.get("/demo/events")
def demo_events(
    limit: int = 30,
    lookback_minutes: int = DEFAULT_LOOKBACK_MINUTES,
    _user: dict = Depends(require_ops_user)
):

    safe_limit = max(
        1,
        min(limit, 100)
    )

    with get_connection() as conn:

        with conn.cursor(
            cursor_factory=DictCursor
        ) as cur:

            cur.execute(
                """
                WITH valid_events AS (
                    SELECT
                        c.event_id,
                        c.payment_status,
                        c.payment_method,
                        c.total_amount::TEXT AS total_amount,
                        c.province,
                        c.processed_at AS observed_at,
                        'valid' AS validation_status,
                        p.risk_level,
                        p.risk_score::TEXT AS risk_score
                    FROM clean_transaction_events c
                    LEFT JOIN LATERAL (
                        SELECT
                            risk_level,
                            risk_score
                        FROM transaction_predictions
                        WHERE event_id = c.event_id
                        ORDER BY predicted_at DESC
                        LIMIT 1
                    ) p ON TRUE
                    WHERE c.processed_at >=
                        NOW() -
                        (%s * INTERVAL '1 minute')
                ),
                invalid_events AS (
                    SELECT
                        COALESCE(i.event_id, 'unknown') AS event_id,
                        i.raw_payload ->> 'payment_status' AS payment_status,
                        i.raw_payload ->> 'payment_method' AS payment_method,
                        i.raw_payload ->> 'total_amount' AS total_amount,
                        i.raw_payload ->> 'province' AS province,
                        i.created_at AS observed_at,
                        i.error_type AS validation_status,
                        NULL AS risk_level,
                        NULL AS risk_score
                    FROM invalid_transaction_events i
                    WHERE i.created_at >=
                        NOW() -
                        (%s * INTERVAL '1 minute')
                )
                SELECT *
                FROM (
                    SELECT * FROM valid_events
                    UNION ALL
                    SELECT * FROM invalid_events
                ) events
                ORDER BY observed_at DESC
                LIMIT %s
                """,
                (
                    lookback_minutes,
                    lookback_minutes,
                    safe_limit
                )
            )

            items = []

            for row in cur.fetchall():

                item = dict(row)

                item["observed_at"] = (
                    item["observed_at"].isoformat()
                )

                items.append(item)

    return {

        "items":
            items,

        "count":
            len(items)
    }


@app.get("/demo/timeseries")
def demo_timeseries(
    lookback_minutes: int = DEFAULT_LOOKBACK_MINUTES,
    _user: dict = Depends(require_ops_user)
):

    safe_lookback = max(
        1,
        min(lookback_minutes, 240)
    )

    with get_connection() as conn:

        with conn.cursor(
            cursor_factory=DictCursor
        ) as cur:

            cur.execute(
                """
                WITH buckets AS (
                    SELECT generate_series(
                        date_trunc(
                            'minute',
                            NOW() - (%s * INTERVAL '1 minute')
                        ),
                        date_trunc('minute', NOW()),
                        INTERVAL '1 minute'
                    ) AS bucket
                ),
                clean_counts AS (
                    SELECT
                        date_trunc('minute', processed_at) AS bucket,
                        COUNT(*)::INT AS total,
                        COUNT(*) FILTER (
                            WHERE payment_status = 'failed'
                        )::INT AS failed
                    FROM clean_transaction_events
                    WHERE processed_at >=
                        NOW() -
                        (%s * INTERVAL '1 minute')
                    GROUP BY 1
                ),
                invalid_counts AS (
                    SELECT
                        date_trunc('minute', created_at) AS bucket,
                        COUNT(*)::INT AS invalid
                    FROM invalid_transaction_events
                    WHERE created_at >=
                        NOW() -
                        (%s * INTERVAL '1 minute')
                    GROUP BY 1
                ),
                prediction_counts AS (
                    SELECT
                        date_trunc('minute', predicted_at) AS bucket,
                        COUNT(*) FILTER (
                            WHERE risk_level = 'high'
                        )::INT AS high_risk
                    FROM transaction_predictions
                    WHERE predicted_at >=
                        NOW() -
                        (%s * INTERVAL '1 minute')
                    GROUP BY 1
                )
                SELECT
                    b.bucket,
                    COALESCE(c.total, 0)::INT AS total,
                    COALESCE(c.failed, 0)::INT AS failed,
                    COALESCE(i.invalid, 0)::INT AS invalid,
                    COALESCE(p.high_risk, 0)::INT AS high_risk
                FROM buckets b
                LEFT JOIN clean_counts c
                    ON c.bucket = b.bucket
                LEFT JOIN invalid_counts i
                    ON i.bucket = b.bucket
                LEFT JOIN prediction_counts p
                    ON p.bucket = b.bucket
                ORDER BY b.bucket
                """,
                (
                    safe_lookback,
                    safe_lookback,
                    safe_lookback,
                    safe_lookback
                )
            )

            points = []

            for row in cur.fetchall():

                point = dict(row)

                point["bucket"] = (
                    point["bucket"].isoformat()
                )

                points.append(point)

    return {

        "items":
            points,

        "count":
            len(points)
    }


@app.post("/demo/reset")
def demo_reset(
    _user: dict = Depends(require_ops_user)
):

    with get_connection() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                TRUNCATE TABLE
                    transaction_predictions,
                    incident_reports,
                    invalid_transaction_events,
                    clean_transaction_events,
                    raw_transaction_events
                RESTART IDENTITY CASCADE
                """
            )

        conn.commit()

    return {

        "status":
            "ok",

        "message":
            "Demo data reset"
    }
