import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  Boxes,
  ClipboardCheck,
  FolderTree,
  MessageSquare,
  PackageCheck,
  RefreshCw,
  ScrollText,
  ShoppingBag,
  Sparkles,
  Store,
  Users,
} from "lucide-react";
import { Link } from "react-router";
import { adminService, type AdminDashboard } from "../../lib/api";
import { AdminPageHeader, AdminStatusBadge } from "../../features/admin/components/AdminUi";
import { toast } from "../../lib/toast";

export default function AdminOverviewPage() {
  const [metrics, setMetrics] = useState<AdminDashboard | null>(null);
  const [loading, setLoading] = useState(true);

  const loadDashboard = () => {
    setLoading(true);
    adminService
      .getDashboard()
      .then((data) => setMetrics(data))
      .catch(() => {
        setMetrics(null);
        toast.error(
          "Không thể tải số liệu quản trị. Kiểm tra quyền truy cập hoặc kết nối rồi thử lại.",
          { id: "admin-overview-error" },
        );
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const aiErrorRate = metrics?.ai_error_rate_7d ?? 0;
  const pendingProducts = metrics?.pending_products ?? 0;

  return (
    <div className="adm-page">
      <AdminPageHeader
        eyebrow="HỆ THỐNG QUẢN TRỊ"
        title="Dashboard toàn sàn"
        description="Theo dõi sức khỏe vận hành, hàng đợi kiểm duyệt và hiệu năng AI trực tiếp từ cơ sở dữ liệu."
        actions={
          <button
            type="button"
            className="adm-btn"
            onClick={loadDashboard}
            disabled={loading}
          >
            <RefreshCw size={14} className={loading ? "rec-spin" : ""} />
            {loading ? "Đang đồng bộ…" : "Làm mới số liệu"}
          </button>
        }
      />

      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          <p className="adm-subtitle" style={{ margin: 0 }}>
            Đang tải số liệu thống kê toàn sàn...
          </p>
        </div>
      ) : metrics ? (
        <>
          <section className="adm-kpi-grid" aria-label="Chỉ số cốt lõi">
            <Link className="adm-kpi-card" to="/admin/customers">
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Người dùng</span>
                <span className="adm-kpi-icon">
                  <Users size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">{metrics.users.toLocaleString("vi-VN")}</div>
              <div className="adm-kpi-foot">
                <span>Tài khoản khách hàng &amp; nhân sự</span>
                <span className="adm-kpi-cta">
                  Xem <ArrowRight size={12} />
                </span>
              </div>
            </Link>

            <Link className="adm-kpi-card" to="/admin/sellers">
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Gian hàng</span>
                <span className="adm-kpi-icon brand">
                  <Store size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">{metrics.shops.toLocaleString("vi-VN")}</div>
              <div className="adm-kpi-foot">
                <span>Cửa hàng hoạt động trên sàn</span>
                <span className="adm-kpi-cta">
                  Xem <ArrowRight size={12} />
                </span>
              </div>
            </Link>

            <Link className="adm-kpi-card" to="/admin/orders">
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Tổng đơn hàng</span>
                <span className="adm-kpi-icon good">
                  <ShoppingBag size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">{metrics.orders.toLocaleString("vi-VN")}</div>
              <div className="adm-kpi-foot">
                <span>Đơn hàng ghi nhận toàn sàn</span>
                <span className="adm-kpi-cta">
                  Xem <ArrowRight size={12} />
                </span>
              </div>
            </Link>

            <Link className="adm-kpi-card" to="/admin/moderation">
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Sản phẩm trên sàn</span>
                <span className="adm-kpi-icon info">
                  <Boxes size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">{metrics.products.toLocaleString("vi-VN")}</div>
              <div className="adm-kpi-foot">
                <span>Danh mục sản phẩm trong DB</span>
                <span className="adm-kpi-cta">
                  Xem <ArrowRight size={12} />
                </span>
              </div>
            </Link>
          </section>

          <section className="adm-kpi-grid-3" aria-label="Hàng đợi & Trí tuệ nhân tạo">
            <Link
              className={`adm-kpi-card ${pendingProducts > 0 ? "attention" : ""}`}
              to="/admin/moderation"
            >
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Sản phẩm chờ kiểm duyệt</span>
                <span className={`adm-kpi-icon ${pendingProducts > 0 ? "warn" : "good"}`}>
                  <PackageCheck size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">{pendingProducts.toLocaleString("vi-VN")}</div>
              <div className="adm-kpi-foot">
                <span>
                  {pendingProducts > 0
                    ? "Cần quản trị viên phê duyệt ngay"
                    : "Hàng đợi kiểm duyệt đã sạch"}
                </span>
                <span className="adm-kpi-cta">
                  Xử lý <ArrowRight size={12} />
                </span>
              </div>
            </Link>

            <Link className="adm-kpi-card dark-feature" to="/admin/ai-analytics">
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Lượt hỏi AI (7 ngày)</span>
                <span className="adm-kpi-icon">
                  <Bot size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">
                {(metrics.ai_turns_7d ?? 0).toLocaleString("vi-VN")}
              </div>
              <div className="adm-kpi-foot">
                <span>Tỷ lệ lỗi: {(aiErrorRate * 100).toFixed(1)}%</span>
                <span className="adm-kpi-cta">
                  Chi tiết <ArrowRight size={12} />
                </span>
              </div>
            </Link>

            <Link className="adm-kpi-card" to="/admin/ai-analytics">
              <div className="adm-kpi-top">
                <span className="adm-kpi-label">Phiên hội thoại AI</span>
                <span className="adm-kpi-icon info">
                  <MessageSquare size={17} />
                </span>
              </div>
              <div className="adm-kpi-value">
                {(metrics.ai_conversations ?? 0).toLocaleString("vi-VN")}
              </div>
              <div className="adm-kpi-foot">
                <span>Tổng phiên lưu trữ trong DB</span>
                <AdminStatusBadge status={aiErrorRate > 0.05 ? "rejected" : "active"} />
              </div>
            </Link>
          </section>
        </>
      ) : (
        <div className="adm-alert error" role="alert">
          <span className="adm-alert-main">
            <AlertTriangle size={17} />
            <span>
              Không thể tải số liệu quản trị. Kiểm tra quyền truy cập hoặc kết nối rồi thử lại.
            </span>
          </span>
          <button type="button" className="adm-btn adm-btn-sm" onClick={loadDashboard}>
            Thử lại
          </button>
        </div>
      )}

      <section className="adm-card" aria-label="Trung tâm điều hành">
        <div className="adm-card-head">
          <div>
            <h3>Trung tâm điều hành nền tảng</h3>
            <p>Truy cập nhanh các phân hệ quản trị, kiểm duyệt nội dung và vận hành ML/AI.</p>
          </div>
        </div>
        <div className="adm-card-pad">
          <div className="adm-command-grid">
            <Link className="adm-command-card" to="/admin/customers">
              <span className="adm-command-icon">
                <Users size={19} />
              </span>
              <span>
                <strong>Người dùng</strong>
                <small>Tra cứu hồ sơ, trạng thái và khóa/mở tài khoản</small>
              </span>
              <ArrowRight size={16} className="adm-command-arrow" />
            </Link>

            <Link className="adm-command-card" to="/admin/seller-approvals">
              <span className="adm-command-icon brand">
                <ClipboardCheck size={19} />
              </span>
              <span>
                <strong>Duyệt gian hàng</strong>
                <small>Xét duyệt hồ sơ đăng ký mở cửa hàng mới</small>
              </span>
              <ArrowRight size={16} className="adm-command-arrow" />
            </Link>

            <Link className="adm-command-card" to="/admin/moderation">
              <span className="adm-command-icon brand">
                <PackageCheck size={19} />
              </span>
              <span>
                <strong>Kiểm duyệt sản phẩm</strong>
                <small>Duyệt hoặc từ chối sản phẩm người bán gửi lên</small>
              </span>
              <ArrowRight size={16} className="adm-command-arrow" />
            </Link>

            <Link className="adm-command-card" to="/admin/sellers">
              <span className="adm-command-icon">
                <Store size={19} />
              </span>
              <span>
                <strong>Gian hàng &amp; Người bán</strong>
                <small>Giám sát danh sách cửa hàng trên toàn sàn</small>
              </span>
              <ArrowRight size={16} className="adm-command-arrow" />
            </Link>

            <Link className="adm-command-card" to="/admin/orders">
              <span className="adm-command-icon good">
                <ShoppingBag size={19} />
              </span>
              <span>
                <strong>Đơn hàng toàn sàn</strong>
                <small>Theo dõi trạng thái và giá trị đơn hàng theo thời gian</small>
              </span>
              <ArrowRight size={16} className="adm-command-arrow" />
            </Link>

            <Link className="adm-command-card" to="/admin/recommendation">
              <span className="adm-command-icon">
                <Sparkles size={19} />
              </span>
              <span>
                <strong>Recommendation ML</strong>
                <small>Trích xuất dataset, huấn luyện &amp; kích hoạt mô hình</small>
              </span>
              <ArrowRight size={16} className="adm-command-arrow" />
            </Link>
          </div>
        </div>
        <div className="adm-command-footer">
          <Link to="/admin/ai-analytics">
            <Bot size={14} /> Thống kê AI Assistant
          </Link>
          <Link to="/admin/catalog">
            <FolderTree size={14} /> Danh mục &amp; thương hiệu
          </Link>
          <Link to="/admin/system">
            <Activity size={14} /> Kiểm tra hệ thống
          </Link>
          <Link to="/admin/audit">
            <ScrollText size={14} /> Nhật ký quản trị
          </Link>
        </div>
      </section>
    </div>
  );
}
