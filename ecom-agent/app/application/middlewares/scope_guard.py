"""Fast pre-LLM off-topic scope guard and standardized mode-aware refusal responses."""

from __future__ import annotations

import re
from uuid import UUID

from app.domain.chat import ChatMode, ChatResponse, ConversationState

OFF_TOPIC_REFUSALS: dict[str, str] = {
    "guest": (
        "Xin lỗi, tôi là trợ lý mua sắm của NAOH Shop nên chỉ hỗ trợ tìm kiếm sản phẩm, "
        "so sánh, xem thông tin cửa hàng và giải đáp chính sách mua sắm. "
        "Tôi không thể thực hiện các yêu cầu ngoài phạm vi này."
    ),
    "customer": (
        "Xin lỗi, tôi là trợ lý mua sắm của NAOH Shop nên chỉ hỗ trợ tìm kiếm/so sánh sản phẩm, "
        "giỏ hàng, đơn hàng, cửa hàng và chính sách của hệ thống. "
        "Tôi không thể thực hiện các yêu cầu ngoài phạm vi này."
    ),
    "seller": (
        "Xin lỗi, tôi là trợ lý người bán của NAOH Shop nên chỉ hỗ trợ quản lý gian hàng, "
        "đơn hàng, tồn kho, doanh thu, đánh giá và hộp thư khách hàng. "
        "Tôi không thể thực hiện các yêu cầu ngoài phạm vi này."
    ),
    "admin": (
        "Xin lỗi, tôi là trợ lý quản trị của NAOH Shop nên chỉ hỗ trợ giám sát vận hành, "
        "kiểm tra sức khỏe dịch vụ, thống kê AI và kiểm duyệt sản phẩm. "
        "Tôi không thể thực hiện các yêu cầu ngoài phạm vi này."
    ),
}

_DOMAIN_SIGNALS = re.compile(
    r"\b(sản phẩm|mua|bán|giá|shop|cửa hàng|gian hàng|đơn hàng|đơn mua|giỏ hàng|tồn kho|"
    r"sku|biến thể|vận chuyển|phí ship|giao hàng|đổi trả|hoàn tiền|bảo hành|thanh toán|"
    r"cod|đánh giá|review|yêu thích|wishlist|theo dõi|follow|chính sách|hộp thư|doanh thu|"
    r"kiểm duyệt|hệ thống|admin|seller|naoh|tài khoản|địa chỉ|voucher|mã giảm giá|"
    r"sách|điện thoại|laptop|tai nghe|áo|quần|giày|mỹ phẩm|đồ gia dụng|thiết bị)\b",
    re.IGNORECASE,
)

_OFF_TOPIC_PATTERNS = re.compile(
    r"("
    # Coding / programming / homework
    r"(viết|tạo|làm|sửa|debug|giải thích)\s+(giúp\s+(mình|tôi)\s+)?(code|đoạn code|chương trình|hàm|script|thuật toán|regex|sql|html|css|python|javascript|typescript|java|c\+\+|react|fastapi)"
    r"|\b(fibonacci|leetcode|binary search|bubble sort|quick sort|hello world)\b"
    # Math / physics / chemistry exercises
    r"|(giải|tính|chứng minh)\s+(giúp\s+(mình|tôi)\s+)?(bài tập|phương trình|bất phương trình|tích phân|đạo hàm|hệ phương trình|toán|vật lý|hóa học)"
    r"|^\s*\d+\s*[\+\-\*\/×÷]\s*\d+(\s*[\+\-\*\/×÷]\s*\d+)*(\s*(=|bằng mấy))?\s*\??\s*$"
    # Creative writing / entertainment / fortune telling
    r"|(viết|làm|sáng tác)\s+(giúp\s+(mình|tôi)\s+)?(thơ|bài thơ|truyện|tiểu thuyết|bài văn|bài luận|kịch bản|bài hát|rap|văn mẫu)"
    r"|\b(kể chuyện cười|bói toán|tử vi|cung hoàng đạo|xổ số|vietlott|soi cầu)\b"
    # Weather / politics / sports / finance / crypto
    r"|(dự báo\s+)?thời tiết\s+(hôm nay|ngày mai|tuần này|ở|tại)"
    r"|\b(tổng thống|thủ tướng|bầu cử|chiến tranh|world cup|ngoại hạng anh|tỷ số bóng đá|giá vàng hôm nay|giá bitcoin|tiền ảo|đầu tư chứng khoán|mã cổ phiếu)\b"
    # Medical / legal advice
    r"|(chẩn đoán bệnh|kê đơn thuốc|uống thuốc gì|chữa bệnh|tư vấn pháp lý|luật sư tư vấn)"
    r")",
    re.IGNORECASE,
)


def get_off_topic_refusal(mode: ChatMode | str) -> str:
    return OFF_TOPIC_REFUSALS.get(str(mode), OFF_TOPIC_REFUSALS["customer"])


def detect_off_topic_refusal(message: str, mode: ChatMode | str) -> str | None:
    """Return a refusal message when input is unambiguously off-topic, else None."""
    cleaned = message.strip()
    if not cleaned:
        return None
    if _DOMAIN_SIGNALS.search(cleaned):
        return None
    if _OFF_TOPIC_PATTERNS.search(cleaned):
        return get_off_topic_refusal(mode)
    return None


def build_off_topic_response(
    *,
    conversation_id: UUID,
    mode: ChatMode,
    trace_id: str,
    state: ConversationState,
) -> ChatResponse:
    """Construct a clean, tool-free refusal response with no products/shops/actions."""
    return ChatResponse(
        conversation_id=conversation_id,
        mode=mode,
        trace_id=trace_id,
        answer=get_off_topic_refusal(mode),
        products=[],
        shops=[],
        applied_filters=state.model_filters(),
        clarification=None,
        comparison=[],
        pending_action=None,
    )


def check_middleware_scope_refusal(middlewares, *, mode: ChatMode, message: str) -> str | None:
    """Return the first pre-LLM scope refusal produced by any registered middleware."""
    for middleware in middlewares:
        checker = getattr(middleware, "check_scope_refusal", None)
        if callable(checker):
            refusal = checker(mode=mode, message=message)
            if refusal:
                return refusal
    return None


async def prepare_turn_inputs(
    middlewares,
    *,
    mode: ChatMode,
    message: str,
    history,
    state: ConversationState,
    page_context=None,
) -> list[dict]:
    """Assemble base turn messages and run all registered before_turn middlewares."""
    import json

    input_items: list[dict] = [
        *({"role": turn.role, "content": turn.content} for turn in history),
        {"role": "user", "content": message},
        {
            "role": "system",
            "content": (
                "Current structured conversation state: "
                f"{json.dumps(state.prompt_context(), ensure_ascii=False)}"
            ),
        },
    ]
    for middleware in middlewares:
        try:
            input_items = await middleware.before_turn(
                mode=mode,
                message=message,
                state=state,
                input_items=input_items,
                page_context=page_context,
            )
        except TypeError:
            input_items = await middleware.before_turn(
                mode=mode,
                message=message,
                state=state,
                input_items=input_items,
            )
    return input_items
