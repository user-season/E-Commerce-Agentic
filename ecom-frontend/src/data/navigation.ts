import type { NavItem } from "../features/marketplace/components/WorkspaceLayout";

export const customerNav: NavItem[] = [
  { label: "Tổng quan tài khoản", to: "/account" },
  { label: "Thông tin cá nhân", to: "/account/profile" },
  { label: "Bảo mật tài khoản", to: "/account/security" },
  { label: "Sổ địa chỉ", to: "/account/addresses" },
  { label: "Đơn hàng của tôi", to: "/account/orders" },
  { label: "Đánh giá của tôi", to: "/account/reviews" },
  { label: "Sản phẩm yêu thích", to: "/account/wishlist" },
  { label: "Cửa hàng theo dõi", to: "/account/followed-shops" },
  { label: "Thông báo", to: "/account/notifications" },
  { label: "Tin nhắn", to: "/account/messages" },
  { label: "Xóa tài khoản", to: "/account/delete" },
];

export const sellerNav: NavItem[] = [
  { label: "Tổng quan gian hàng", to: "/seller" },
  { label: "Đăng ký gian hàng", to: "/seller/register" },
  { label: "Thông tin cửa hàng", to: "/seller/shop" },
  { label: "Sản phẩm", to: "/seller/products" },
  { label: "Tạo sản phẩm", to: "/seller/products/new" },
  { label: "Đơn hàng", to: "/seller/orders" },
  { label: "Đánh giá & phản hồi", to: "/seller/reviews" },
  { label: "Hộp thư", to: "/seller/messages" },
];

export const adminNav: NavItem[] = [
  { label: "Dashboard toàn sàn", to: "/admin" },
  { label: "Khách hàng", to: "/admin/customers" },
  { label: "Người bán & gian hàng", to: "/admin/sellers" },
  { label: "Duyệt gian hàng", to: "/admin/seller-approvals" },
  { label: "Kiểm duyệt sản phẩm", to: "/admin/moderation" },
  { label: "Danh mục & thương hiệu", to: "/admin/catalog" },
  { label: "Đơn hàng", to: "/admin/orders" },
  { label: "Kiểm tra hệ thống", to: "/admin/system" },
  { label: "Mô hình & huấn luyện", to: "/admin/recommendation" },
  { label: "Thống kê AI Assistant", to: "/admin/ai-analytics" },
  { label: "Nhật ký quản trị", to: "/admin/audit" },
];
