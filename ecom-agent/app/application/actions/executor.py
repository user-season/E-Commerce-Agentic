"""Human-in-the-Loop (HITL) confirmed action executor."""

from __future__ import annotations

from uuid import UUID

from app.domain.actions import ActionExecuteRequest, ActionExecuteResponse
from app.infrastructure.backend.actions import BackendActionsClient
from app.infrastructure.backend.errors import CatalogNotFound, CatalogRequestError, CatalogUnavailable


def _require_uuid(payload: dict, key: str) -> UUID:
    raw = payload.get(key)
    if not isinstance(raw, str):
        raise CatalogRequestError(f"Thiếu tham số hợp lệ: {key}")
    try:
        return UUID(raw)
    except ValueError as exc:
        raise CatalogRequestError(f"UUID không hợp lệ cho {key}") from exc


class ActionExecutor:
    """Executes explicitly confirmed HITL actions using the caller's JWT access token."""

    def __init__(self, backend_actions: BackendActionsClient) -> None:
        self._backend = backend_actions

    async def execute(
        self,
        *,
        request: ActionExecuteRequest,
        access_token: str,
    ) -> ActionExecuteResponse:
        payload = request.payload
        action_type = request.action_type
        try:
            data, message = await self._dispatch(action_type, payload, access_token)
            return ActionExecuteResponse(
                action_id=request.action_id,
                action_type=action_type,
                success=True,
                message=message,
                data=data,
            )
        except (CatalogNotFound, CatalogRequestError, CatalogUnavailable) as exc:
            return ActionExecuteResponse(
                action_id=request.action_id,
                action_type=action_type,
                success=False,
                message=str(exc),
                data={},
            )

    async def _dispatch(
        self,
        action_type: str,
        payload: dict,
        access_token: str,
    ) -> tuple[dict, str]:
        if action_type == "add_to_cart":
            variant_id = _require_uuid(payload, "variant_id")
            quantity = max(1, min(int(payload.get("quantity", 1)), 99))
            data = await self._backend.add_to_cart(access_token, variant_id, quantity)
            return data, f"Đã thêm {quantity} sản phẩm vào giỏ hàng."

        if action_type == "toggle_wishlist":
            product_id = _require_uuid(payload, "product_id")
            add = bool(payload.get("add", True))
            data = await self._backend.set_wishlist(access_token, product_id, add=add)
            msg = "Đã thêm vào danh sách yêu thích." if add else "Đã xóa khỏi danh sách yêu thích."
            return data, msg

        if action_type == "follow_shop":
            shop_id = _require_uuid(payload, "shop_id")
            follow = bool(payload.get("follow", True))
            data = await self._backend.set_follow_shop(access_token, shop_id, follow=follow)
            msg = "Đã theo dõi cửa hàng." if follow else "Đã bỏ theo dõi cửa hàng."
            return data, msg

        if action_type == "cancel_shop_order":
            shop_order_id = _require_uuid(payload, "shop_order_id")
            data = await self._backend.cancel_shop_order(access_token, shop_order_id)
            return data, "Đã hủy đơn hàng thành công."

        if action_type == "advance_shop_order":
            shop_order_id = _require_uuid(payload, "shop_order_id")
            data = await self._backend.advance_shop_order(access_token, shop_order_id)
            return data, "Đã chuyển trạng thái đơn hàng thành công."

        if action_type == "reply_review":
            shop_id = _require_uuid(payload, "shop_id")
            review_id = _require_uuid(payload, "review_id")
            reply = str(payload.get("reply", "")).strip()
            if len(reply) < 2:
                raise CatalogRequestError("Nội dung phản hồi đánh giá quá ngắn.")
            data = await self._backend.reply_review(access_token, shop_id, review_id, reply)
            return data, "Đã gửi phản hồi đánh giá cho khách hàng."

        if action_type == "send_conversation_reply":
            conversation_id = _require_uuid(payload, "conversation_id")
            body = str(payload.get("body", "")).strip()
            if not body:
                raise CatalogRequestError("Nội dung tin nhắn không được để trống.")
            data = await self._backend.send_conversation_reply(access_token, conversation_id, body)
            return data, "Đã gửi tin nhắn trả lời khách hàng."

        if action_type == "adjust_variant_stock":
            variant_id = _require_uuid(payload, "variant_id")
            delta = int(payload.get("delta", 0))
            reason = str(payload.get("reason", "")).strip()
            if delta == 0 or len(reason) < 3:
                raise CatalogRequestError("Số lượng điều chỉnh phải khác 0 và lý do từ 3 ký tự.")
            data = await self._backend.adjust_variant_stock(access_token, variant_id, delta, reason)
            return data, f"Đã điều chỉnh tồn kho ({delta:+d})."

        raise CatalogRequestError(f"Unsupported action type: {action_type}")
