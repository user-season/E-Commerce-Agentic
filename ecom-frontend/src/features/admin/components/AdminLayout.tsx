import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";
import {
  Activity,
  ArrowUpRight,
  Bot,
  ChevronRight,
  ClipboardCheck,
  FolderTree,
  LayoutDashboard,
  LogOut,
  Menu,
  PackageCheck,
  ScrollText,
  ShoppingBag,
  Sparkles,
  Store,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { useAuth } from "../../../app/providers/AuthProvider";
import { useShop } from "../../../app/providers/ShopProvider";
import { ChatWidget } from "../../../components/chat/ChatWidget";
import { ToastViewport } from "../../../components/ui/ToastViewport";
import { toast } from "../../../lib/toast";
import { initials } from "./AdminUi";
import "../../../styles/admin.css";

interface AdminNavEntry {
  label: string;
  to: string;
  icon: LucideIcon;
  end?: boolean;
}

interface AdminNavGroup {
  title: string;
  items: AdminNavEntry[];
}

const ADMIN_NAV_GROUPS: AdminNavGroup[] = [
  {
    title: "Tổng quan",
    items: [
      { label: "Dashboard toàn sàn", to: "/admin", icon: LayoutDashboard, end: true },
    ],
  },
  {
    title: "Vận hành & Kiểm duyệt",
    items: [
      { label: "Khách hàng", to: "/admin/customers", icon: Users },
      { label: "Người bán & gian hàng", to: "/admin/sellers", icon: Store },
      { label: "Duyệt gian hàng", to: "/admin/seller-approvals", icon: ClipboardCheck },
      { label: "Kiểm duyệt sản phẩm", to: "/admin/moderation", icon: PackageCheck },
      { label: "Đơn hàng", to: "/admin/orders", icon: ShoppingBag },
      { label: "Danh mục & thương hiệu", to: "/admin/catalog", icon: FolderTree },
    ],
  },
  {
    title: "AI & Recommendation",
    items: [
      { label: "Mô hình & huấn luyện", to: "/admin/recommendation", icon: Sparkles },
      { label: "Thống kê AI Assistant", to: "/admin/ai-analytics", icon: Bot },
    ],
  },
  {
    title: "Hệ thống & Bảo mật",
    items: [
      { label: "Kiểm tra hệ thống", to: "/admin/system", icon: Activity },
      { label: "Nhật ký quản trị", to: "/admin/audit", icon: ScrollText },
    ],
  },
];

const FLAT_NAV = ADMIN_NAV_GROUPS.flatMap((group) => group.items);

function resolveBreadcrumb(pathname: string): { section: string; detail?: string } {
  const exact = FLAT_NAV.find((item) => item.to === pathname);
  if (exact) return { section: exact.label };

  const parent = FLAT_NAV.find(
    (item) => item.to !== "/admin" && pathname.startsWith(`${item.to}/`),
  );
  if (parent) {
    return { section: parent.label, detail: "Chi tiết" };
  }
  return { section: "Quản trị hệ thống" };
}

export function AdminLayout() {
  const [railOpen, setRailOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const auth = useAuth();
  const shop = useShop();

  useEffect(() => {
    setRailOpen(false);
  }, [location.pathname]);

  const crumb = resolveBreadcrumb(location.pathname);

  const handleLogout = () => {
    auth.logout();
    toast.success("Đã đăng xuất thành công");
    navigate("/auth/login");
  };

  return (
    <div className={`admin-shell ${railOpen ? "rail-open" : ""}`}>
      <div
        className="admin-backdrop"
        aria-hidden="true"
        onClick={() => setRailOpen(false)}
      />

      <aside className="admin-rail" aria-label="Điều hướng quản trị">
        <div className="admin-rail-brand">
          <Link to="/admin" className="admin-brand-link">
            <span className="admin-brand-mark" aria-hidden="true">N</span>
            <span className="admin-brand-text">
              <span className="admin-brand-name">
                NAOH<em>.</em>
              </span>
              <span className="admin-brand-sub">Admin Console</span>
            </span>
          </Link>
          <button
            type="button"
            className="admin-rail-close"
            onClick={() => setRailOpen(false)}
            aria-label="Đóng thanh điều hướng"
          >
            <X size={16} />
          </button>
        </div>

        <nav className="admin-rail-scroll">
          {ADMIN_NAV_GROUPS.map((group) => (
            <div className="admin-nav-group" key={group.title}>
              <span className="admin-nav-group-title">{group.title}</span>
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `admin-nav-item ${isActive ? "active" : ""}`
                    }
                  >
                    <Icon size={17} />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="admin-rail-footer">
          <div className="admin-profile-card">
            <span className="admin-avatar" aria-hidden="true">
              {initials(auth.user?.name, "AD")}
            </span>
            <div className="admin-profile-meta">
              <strong>{auth.user?.name || "Quản trị viên"}</strong>
              <span>{auth.user?.email || "admin@naoh.shop"}</span>
            </div>
          </div>
          <div className="admin-rail-footer-actions">
            <Link to="/" className="admin-rail-btn">
              <Store size={13} />
              Cửa hàng
            </Link>
            <button
              type="button"
              className="admin-rail-btn logout"
              onClick={handleLogout}
            >
              <LogOut size={13} />
              Đăng xuất
            </button>
          </div>
        </div>
      </aside>

      <div className="admin-stage">
        <header className="admin-topbar">
          <div className="admin-topbar-left">
            <button
              type="button"
              className="admin-menu-trigger"
              onClick={() => setRailOpen(true)}
              aria-label="Mở thanh điều hướng"
            >
              <Menu size={18} />
            </button>
            <nav className="admin-breadcrumb" aria-label="Đường dẫn hiện tại">
              <span className="admin-breadcrumb-root">NAOH Admin</span>
              <ChevronRight size={14} className="admin-breadcrumb-sep" />
              <span className="admin-breadcrumb-current">{crumb.section}</span>
              {crumb.detail && (
                <>
                  <ChevronRight size={14} className="admin-breadcrumb-sep" />
                  <span className="admin-breadcrumb-current">{crumb.detail}</span>
                </>
              )}
            </nav>
          </div>

          <div className="admin-topbar-right">
            <span className="admin-env-pill" title="Hệ thống đang hoạt động">
              <span className="admin-env-dot" aria-hidden="true" />
              Trực tuyến
            </span>
            <Link to="/" className="admin-storefront-link">
              <span>Xem cửa hàng</span>
              <ArrowUpRight size={14} />
            </Link>
          </div>
        </header>

        <main className="admin-main">
          <Outlet />
        </main>
      </div>

      <ChatWidget key={auth.user?.id ?? "anonymous"} defaultMode="admin" />

      <ToastViewport
        legacyMessage={shop.toast}
        onDismissLegacy={shop.dismissToast}
      />
    </div>
  );
}
