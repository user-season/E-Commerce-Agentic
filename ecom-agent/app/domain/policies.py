"""Approved platform policies and FAQs with explicit provenance and scope."""

from typing import Literal

PolicyTopic = Literal[
    "all", "shipping", "returns", "cancellation", "payment", "warranty", "privacy",
]

SellerPolicyTopic = Literal[
    "all",
    "seller_onboarding",
    "product_moderation",
    "order_fulfillment",
    "shop_vacation",
    "shipping",
    "returns",
    "cancellation",
    "payment",
    "warranty",
    "privacy",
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
            "Khách hàng có thể liên hệ trực tiếp gian hàng qua mục Tin nhắn (/account/messages) để yêu cầu đổi trả khi sản phẩm sai mẫu, thiếu hàng, hư hỏng trong quá trình vận chuyển hoặc lỗi kỹ thuật.",
            "Cần giữ nguyên trạng sản phẩm, phụ kiện kèm theo và cung cấp hình ảnh/video minh chứng khi trao đổi với gian hàng.",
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
            "Trợ lý mua sắm không tự ý thực hiện hủy đơn thay khách hàng; khi khách yêu cầu hủy đơn hợp lệ (PENDING/CONFIRMED), trợ lý chỉ tạo thẻ đề xuất (HITL) chờ khách hàng bấm Xác nhận trực tiếp trên giao diện.",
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


SELLER_POLICIES: dict[str, dict[str, object]] = {
    "seller_onboarding": {
        "topic": "seller_onboarding",
        "title": "Quy trình đăng ký và duyệt gian hàng",
        "scope": "Người bán mới",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "seller_operations_handbook",
        "rules": [
            "Người bán gửi hồ sơ đăng ký mở gian hàng tại mục Đăng ký gian hàng (/seller/register) với tên shop, đường dẫn slug duy nhất và loại hình cá nhân hoặc doanh nghiệp.",
            "Mỗi tài khoản chỉ có thể có một hồ sơ đang chờ duyệt (pending) tại cùng thời điểm.",
            "Khi ban quản trị duyệt hồ sơ, hệ thống tự động tạo gian hàng và cấp vai trò SELLER; nếu bị từ chối, lý do chi tiết hiển thị trong mục rejection_reason để người bán điều chỉnh và nộp lại.",
        ],
    },
    "product_moderation": {
        "topic": "product_moderation",
        "title": "Quy trình đăng tải và kiểm duyệt sản phẩm",
        "scope": "Danh mục sản phẩm người bán",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "seller_operations_handbook",
        "rules": [
            "Sản phẩm đi qua vòng đời trạng thái: draft (nháp) → pending (chờ duyệt) → approved (đã duyệt, hiển thị công khai) hoặc rejected (bị từ chối).",
            "Bắt buộc phải có ít nhất một biến thể SKU trước khi gửi sản phẩm sang kiểm duyệt.",
            "Sản phẩm ở trạng thái draft, rejected hoặc approved đều có thể chỉnh sửa tên, mô tả, thêm/sửa giá và thuộc tính SKU hoặc thêm/xóa ảnh; riêng khi sửa sản phẩm đã duyệt (approved), hệ thống tự động chuyển về trạng thái pending để Admin kiểm duyệt lại. Chỉ sản phẩm đang chờ duyệt (pending) tạm khóa chỉnh sửa nội dung (vẫn điều chỉnh được tồn kho).",
            "Nếu sản phẩm bị từ chối, người bán xem lý do rejection_reason, chỉnh sửa lại trong Seller Center (/seller/products) và gửi duyệt lại.",
        ],
    },
    "order_fulfillment": {
        "topic": "order_fulfillment",
        "title": "Quy trình xử lý và hủy đơn hàng gian hàng",
        "scope": "Vận hành đơn hàng người bán",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "seller_operations_handbook",
        "rules": [
            "Đơn hàng gian hàng chuyển tuần tự theo trạng thái: PENDING → CONFIRMED → PROCESSING → SHIPPED; trạng thái DELIVERED được cập nhật khi khách xác nhận đã nhận hàng.",
            "Người bán chỉ có thể hủy đơn trước khi bàn giao vận chuyển (trước trạng thái SHIPPED); khi hủy thành công, hệ thống tự động giải phóng tồn kho đã giữ chỗ (quantity_reserved).",
            "Trợ lý người bán không tự ý xác nhận/hủy đơn hay sửa tồn kho; với thao tác chuyển trạng thái đơn hoặc điều chỉnh tồn kho từng SKU, trợ lý chỉ tạo thẻ đề xuất (HITL) chờ người bán bấm Xác nhận, hoặc hướng dẫn thao tác trực tiếp tại mục Đơn hàng (/seller/orders) và Sản phẩm (/seller/products).",
        ],
    },
    "shop_vacation": {
        "topic": "shop_vacation",
        "title": "Chế độ tạm nghỉ bán (Vacation Mode)",
        "scope": "Cài đặt gian hàng",
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "source": "seller_operations_handbook",
        "rules": [
            "Khi bật chế độ tạm nghỉ (is_on_vacation=true) tại Thông tin cửa hàng (/seller/shop), gian hàng sẽ tạm ẩn sản phẩm khỏi mua mới nhưng không tự hủy các đơn hàng đã phát sinh.",
            "Người bán vẫn có thể tiếp tục xử lý, giao hàng hoặc trao đổi hộp thư cho các đơn hàng hiện có trong thời gian tạm nghỉ.",
            "Chỉ chủ sở hữu gian hàng (owner) mới có quyền thay đổi cài đặt cửa hàng và mời nhân viên.",
        ],
    },
}


def lookup_seller_policy(topic: SellerPolicyTopic = "all") -> dict[str, object]:
    combined = {**SELLER_POLICIES, **STORE_POLICIES}
    if topic == "all":
        return {
            "version": POLICY_VERSION,
            "effective_date": POLICY_EFFECTIVE_DATE,
            "policies": list(SELLER_POLICIES.values()),
        }
    entry = combined.get(topic)
    return {
        "version": POLICY_VERSION,
        "effective_date": POLICY_EFFECTIVE_DATE,
        "policies": [entry] if entry else [],
    }
