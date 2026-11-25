"""Approved platform policies and FAQs with explicit provenance and scope."""

from typing import Literal

PolicyTopic = Literal[
    "all", "shipping", "returns", "cancellation", "payment", "warranty", "privacy",
]

POLICY_VERSION = "2026.11"
POLICY_EFFECTIVE_DATE = "2026-11-01"

STORE_POLICIES: dict[str, dict[str, object]] = {
    "shipping": {
        "topic": "shipping",
        "title": "Chính sách vận chuyển và phí giao hàng",
        "scope": "Toàn sàn (tính theo từng cửa hàng trong đơn đa shop)",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "platform_policy_handbook",
        "rules": [
            "Đơn hàng mua từ nhiều cửa hàng được tách thành từng đơn shop riêng theo từng cửa hàng.",
            "Chính sách vận chuyển hiện hành của sàn là miễn phí vận chuyển (FREE_SHIPPING); tuy nhiên phí vận chuyển và tổng thanh toán chính xác luôn được xác nhận thông qua báo giá thanh toán (checkout quote) khi có địa chỉ nhận hàng và sản phẩm trong giỏ.",
            "Trạng thái đơn hàng hiển thị theo tiến trình xử lý của cửa hàng; hệ thống hiện chưa cung cấp định vị GPS thời gian thực của đơn vị vận chuyển.",
        ],
    },
    "returns": {
        "topic": "returns",
        "title": "Chính sách đổi trả và hoàn tiền",
        "scope": "Toàn sàn",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "platform_policy_handbook",
        "rules": [
            "Khách hàng có thể yêu cầu đổi trả khi sản phẩm sai mẫu, thiếu hàng, hư hỏng trong quá trình vận chuyển hoặc lỗi kỹ thuật từ nhà sản xuất.",
            "Cần giữ nguyên trạng sản phẩm, phụ kiện kèm theo và cung cấp hình ảnh/video minh chứng khi gửi yêu cầu.",
            "Thời hạn và điều kiện bảo hành cụ thể của từng mặt hàng phụ thuộc vào chính sách riêng của từng cửa hàng trên trang sản phẩm.",
        ],
    },
    "cancellation": {
        "topic": "cancellation",
        "title": "Chính sách hủy đơn hàng",
        "scope": "Đơn hàng của khách hàng",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "platform_policy_handbook",
        "rules": [
            "Khách hàng chỉ có thể tự hủy từng đơn shop khi đơn chưa chuyển sang giai đoạn giao vận.",
            "Nếu đơn đã được bàn giao vận chuyển, khách hàng cần liên hệ trực tiếp cửa hàng để được hỗ trợ xử lý.",
            "Trợ lý mua sắm hiện chỉ hỗ trợ tra cứu trạng thái đơn hàng, không tự thực hiện thao tác hủy đơn thay khách hàng.",
        ],
    },
    "payment": {
        "topic": "payment",
        "title": "Phương thức thanh toán",
        "scope": "Toàn sàn",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "platform_policy_handbook",
        "rules": [
            "Hiện tại hệ thống chỉ hỗ trợ thanh toán khi nhận hàng (COD); các cổng thanh toán trực tuyến chưa được kết nối.",
            "Giá bán và tồn kho cuối cùng luôn được kiểm tra lại tại thời điểm xác nhận đặt hàng (checkout).",
        ],
    },
    "warranty": {
        "topic": "warranty",
        "title": "Chính sách bảo hành",
        "scope": "Tùy theo từng sản phẩm và cửa hàng",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "platform_policy_handbook",
        "rules": [
            "Điều kiện và thời hạn bảo hành phụ thuộc vào thông tin mô tả sản phẩm và chính sách riêng của từng cửa hàng.",
            "Nếu thông tin bảo hành không có trong mô tả sản phẩm, khách hàng nên nhắn tin trực tiếp cho cửa hàng trước khi đặt mua.",
        ],
    },
    "privacy": {
        "topic": "privacy",
        "title": "Quyền riêng tư và bảo mật tài khoản",
        "scope": "Toàn sàn",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "platform_policy_handbook",
        "rules": [
            "Mỗi tài khoản chỉ truy cập được hội thoại, giỏ hàng, địa chỉ và đơn hàng của chính mình.",
            "Trợ lý mua sắm không yêu cầu mật khẩu, mã OTP hay thông tin thẻ ngân hàng trong khung chat.",
        ],
    },
}


def lookup_store_policy(topic: PolicyTopic = "all") -> dict[str, object]:
    if topic == "all":
        return {
            "version": POLICY_VERSION,
            "effective_date": POLICY_EFFECTIVE_DATE,
            "policies": list(STORE_POLICIES.values()),
        }
    entry = STORE_POLICIES.get(topic)
    return {
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "policies": [entry] if entry else [],
    }
