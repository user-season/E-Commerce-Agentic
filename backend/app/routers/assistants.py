import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from psycopg2.extras import Json

from ..config import settings
from ..db import transaction
from ..dependencies import require_roles
from ..forecasting import fetch_seller_forecasts
from ..utils import audit, json_ready


router = APIRouter(prefix="/api/v1/assistants", tags=["Assistants"])
customer_required = require_roles("customer")
seller_required = require_roles("seller")


class AssistantRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


def _request_agent(role: str, question: str, context: dict) -> tuple[str, str]:
    payload = json.dumps({"role": role, "question": question, "context": json_ready(context)}, ensure_ascii=False).encode("utf-8")
    request = Request(
        f"{settings.agent_service_url}/agent/commerce/chat",
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=settings.agent_timeout_seconds) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result["answer"], result.get("model", "unknown")
    except (HTTPError, URLError, TimeoutError, KeyError, ValueError):
        if role == "customer":
            orders = context.get("recent_orders", [])
            if not orders:
                return "Bạn chưa có đơn hàng nào để tra cứu.", "local-rule-based-fallback"
            latest = orders[0]
            return (
                f"Đơn gần nhất {latest['order_number']} đang ở trạng thái {latest['status']} "
                f"và thanh toán {latest['payment_status']}. Mọi thao tác thay đổi đơn đều cần bạn xác nhận.",
                "local-rule-based-fallback",
            )
        metrics = context.get("metrics", {})
        return (
            f"Gian hàng có {metrics.get('pending_orders', 0)} đơn chờ xác nhận và "
            f"{len(context.get('low_stock', []))} SKU sắp hết hàng.",
            "local-rule-based-fallback",
        )


def _save_interaction(user: dict, agent_type: str, question: str, answer: str, tools: list, actions: list, model: str):
    with transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO agent_interactions(user_id,agent_type,question,answer,tools_used,suggested_actions,model)
            VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id
            """,
            (user["id"], agent_type, question, answer, Json(tools), Json(actions), model),
        )
        interaction_id = cursor.fetchone()["id"]
        audit(cursor, user["id"], "assistant.asked", "agent_interaction", interaction_id, {"agent_type": agent_type})
    return interaction_id


@router.post("/customer-support")
def customer_support(payload: AssistantRequest, user: dict = Depends(customer_required)):
    tools = ["get_order_summary", "get_recent_orders"]
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)::INT AS total_orders,
                   COUNT(*) FILTER (WHERE status IN ('pending_confirmation','confirmed'))::INT AS cancellable_orders,
                   COUNT(*) FILTER (WHERE status='delivered')::INT AS delivered_orders
            FROM orders WHERE user_id=%s
            """,
            (user["id"],),
        )
        summary = dict(cursor.fetchone())
        cursor.execute(
            """
            SELECT public_id AS id,order_number,status,payment_status,payment_method,total_amount,
                   tracking_number,carrier,placed_at
            FROM orders WHERE user_id=%s ORDER BY placed_at DESC LIMIT 8
            """,
            (user["id"],),
        )
        orders = [dict(row) for row in cursor.fetchall()]

    actions = []
    question = payload.question.lower()
    if any(word in question for word in ("hủy", "huy", "cancel")):
        target = next((order for order in orders if order["status"] in {"pending_confirmation", "confirmed"}), None)
        if target:
            actions.append({"type": "cancel_order", "order_id": str(target["id"]), "label": f"Hủy đơn {target['order_number']}", "requires_confirmation": True})
    if any(word in question for word in ("trả", "tra hang", "hoàn", "refund")):
        target = next((order for order in orders if order["status"] == "delivered"), None)
        if target:
            actions.append({"type": "request_return", "order_id": str(target["id"]), "label": f"Tạo yêu cầu trả đơn {target['order_number']}", "requires_confirmation": True})

    context = {"order_summary": summary, "recent_orders": orders, "suggested_actions": actions, "tools_used": tools}
    answer, model = _request_agent("customer", payload.question, context)
    interaction_id = _save_interaction(user, "customer_support", payload.question, answer, tools, actions, model)
    return json_ready({"id": interaction_id, "answer": answer, "model": model, "tools_used": tools, "suggested_actions": actions})


@router.post("/seller-copilot")
def seller_copilot(payload: AssistantRequest, user: dict = Depends(seller_required)):
    tools = ["get_seller_metrics", "get_low_stock", "get_demand_forecasts", "get_negative_reviews"]
    with transaction() as cursor:
        cursor.execute("SELECT id,name FROM stores WHERE owner_id=%s", (user["id"],))
        store = cursor.fetchone()
        if not store:
            context = {"metrics": {}, "low_stock": [], "forecasts": [], "negative_reviews": []}
        else:
            cursor.execute(
                """
                SELECT COUNT(*) FILTER (WHERE status='pending_confirmation')::INT AS pending_orders,
                       COUNT(*) FILTER (WHERE status IN ('confirmed','processing','ready_to_ship'))::INT AS processing_orders,
                       COALESCE(SUM(total_amount) FILTER (WHERE placed_at>=NOW()-INTERVAL '30 days'),0) AS gmv_30d
                FROM orders WHERE store_id=%s
                """,
                (store["id"],),
            )
            metrics = dict(cursor.fetchone())
            cursor.execute(
                """
                SELECT p.name AS product_name,v.id AS variant_id,v.sku,v.title,
                       GREATEST(v.stock_quantity-v.reserved_quantity,0) AS available_stock,v.low_stock_threshold
                FROM product_variants v JOIN products p ON p.id=v.product_id
                WHERE p.store_id=%s AND v.is_active
                  AND v.stock_quantity-v.reserved_quantity<=v.low_stock_threshold
                ORDER BY available_stock LIMIT 20
                """,
                (store["id"],),
            )
            low_stock = [dict(row) for row in cursor.fetchall()]
            forecasts = fetch_seller_forecasts(cursor, store["id"], limit=20)
            cursor.execute(
                """
                SELECT p.name AS product_name,r.rating,r.title,r.content,r.created_at
                FROM reviews r JOIN products p ON p.id=r.product_id
                WHERE p.store_id=%s AND r.status='published' AND r.rating<=2
                ORDER BY r.created_at DESC LIMIT 10
                """,
                (store["id"],),
            )
            negative_reviews = [dict(row) for row in cursor.fetchall()]
            context = {"store": dict(store), "metrics": metrics, "low_stock": low_stock, "forecasts": forecasts, "negative_reviews": negative_reviews}

    actions = [
        {"type": "review_pending_orders", "label": "Xem đơn chờ xác nhận", "requires_confirmation": False}
    ]
    if context.get("forecasts"):
        top = context["forecasts"][0]
        if int(top.get("recommended_restock") or 0) > 0:
            actions.append({"type": "review_restock", "variant_id": top["variant_id"], "label": f"Xem đề xuất nhập {top['sku']}", "requires_confirmation": True})
    context.update({"suggested_actions": actions, "tools_used": tools})
    answer, model = _request_agent("seller", payload.question, context)
    interaction_id = _save_interaction(user, "seller_copilot", payload.question, answer, tools, actions, model)
    return json_ready({"id": interaction_id, "answer": answer, "model": model, "tools_used": tools, "suggested_actions": actions, "context": context})
