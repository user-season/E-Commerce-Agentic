import { useEffect, useState } from "react";
import { ArrowRight, Bot, Boxes, ClipboardCheck, Cpu, ShoppingBag, Store, Users } from "lucide-react";
import { Link } from "react-router";
import { adminService, type AdminDashboard } from "../../lib/api";
import { Metric, PageHeading } from "../../features/marketplace/components/WorkspaceLayout";

export default function AdminOverviewPage() {
  const [metrics, setMetrics] = useState<AdminDashboard | null>(null);
  const [loading, setLoading] = useState(true);

  const loadDashboard = () => {
    setLoading(true);
    adminService
      .getDashboard()
      .then((data) => setMetrics(data))
      .catch(() => setMetrics(null))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  return (
    <>
      <PageHeading
        eyebrow="HỆ THỐNG QUẢN TRỊ"
        title="Dashboard toàn sàn"
        description="Thống kê dữ liệu thực tế được truy vấn trực tiếp từ cơ sở dữ liệu."
      />
      <div className="admin-dashboard-actions">
        <button type="button" className="admin-refresh-button" onClick={loadDashboard} disabled={loading}>
          {loading ? "Đang tải…" : "Làm mới thống kê"}
        </button>
      </div>
      {loading ? (
        <div className="workspace-card" role="status"><p>Đang tải số liệu thống kê...</p></div>
      ) : metrics ? (
        <>
          <div className="workspace-metrics">
            <Metric
              label="Người dùng trong DB"
              value={metrics.users}
              subtitle="Tài khoản khách hàng & nhân sự"
            />
            <Metric
              label="Gian hàng trong DB"
              value={metrics.shops}
              subtitle="Cửa hàng đã tạo"
            />
            <Metric
              label="Tổng đơn hàng"
              value={metrics.orders}
              subtitle="Đơn hàng ghi nhận trong DB"
            />
            <Metric
              label="Sản phẩm trên sàn"
              value={metrics.products}
              subtitle="Sản phẩm trong cơ sở dữ liệu"
            />
          </div>
          <div className="workspace-metrics admin-pending-metric">
            <Metric
              label="Sản phẩm chờ kiểm duyệt"
              value={metrics.pending_products}
              subtitle="Cần quản trị viên phê duyệt"
            />
            <Metric
              label="Lượt hỏi AI (7 ngày)"
              value={metrics.ai_turns_7d ?? 0}
              subtitle={`Tỷ lệ lỗi: ${((metrics.ai_error_rate_7d ?? 0) * 100).toFixed(1)}%`}
            />
            <Metric
              label="Phiên hội thoại AI"
              value={metrics.ai_conversations ?? 0}
              subtitle="Tổng số phiên ghi nhận trong DB"
            />
          </div>
        </>
      ) : (
        <div className="workspace-note" role="alert">
          <p>Không thể tải số liệu quản trị. Kiểm tra quyền truy cập hoặc kết nối rồi thử lại.</p>
          <button type="button" className="admin-refresh-button" onClick={loadDashboard}>Thử lại</button>
        </div>
      )}
      <section className="admin-command-center" aria-label="Chức năng quản trị">
        <div className="admin-command-heading">
          <div>
            <span className="eyebrow">TRUNG TÂM ĐIỀU HÀNH</span>
            <h3>Quản trị toàn bộ nền tảng</h3>
          </div>
          <p>Đi tới tác vụ cần xử lý</p>
        </div>
        <div className="admin-command-grid">
          <Link className="admin-command-card" to="/admin/customers">
            <span className="admin-command-icon"><Users size={19} /></span>
            <span><strong>Người dùng</strong><small>Tra cứu, xem hồ sơ và quản lý tài khoản</small></span>
            <ArrowRight size={17} />
          </Link>
          <Link className="admin-command-card" to="/admin/moderation">
            <span className="admin-command-icon"><Boxes size={19} /></span>
            <span><strong>Sản phẩm</strong><small>Kiểm duyệt sản phẩm chờ phê duyệt</small></span>
            <ArrowRight size={17} />
          </Link>
          <Link className="admin-command-card" to="/admin/sellers">
            <span className="admin-command-icon"><Store size={19} /></span>
            <span><strong>Gian hàng</strong><small>Quản lý người bán và cửa hàng</small></span>
            <ArrowRight size={17} />
          </Link>
          <Link className="admin-command-card" to="/admin/orders">
            <span className="admin-command-icon"><ShoppingBag size={19} /></span>
            <span><strong>Đơn hàng</strong><small>Theo dõi đơn hàng toàn sàn</small></span>
            <ArrowRight size={17} />
          </Link>
          <Link className="admin-command-card" to="/admin/seller-approvals">
            <span className="admin-command-icon"><ClipboardCheck size={19} /></span>
            <span><strong>Duyệt gian hàng</strong><small>Xem hồ sơ đăng ký cần xử lý</small></span>
            <ArrowRight size={17} />
          </Link>
          <Link className="admin-command-card" to="/admin/recommendation">
            <span className="admin-command-icon"><Cpu size={19} /></span>
            <span><strong>Recommendation</strong><small>Dataset, huấn luyện và trạng thái mô hình</small></span>
            <ArrowRight size={17} />
          </Link>
          <Link className="admin-command-card" to="/admin/ai-analytics">
            <span className="admin-command-icon"><Bot size={19} /></span>
            <span><strong>Thống kê AI Assistant</strong><small>Lượt hỏi, độ trễ, token và tỷ lệ lỗi (chỉ số liệu)</small></span>
            <ArrowRight size={17} />
          </Link>
        </div>
        <div className="admin-command-footer">
          <Link to="/admin/catalog">Danh mục & thương hiệu</Link>
          <Link to="/admin/reviews">Báo cáo nội dung</Link>
          <Link to="/admin/system">Kiểm tra hệ thống</Link>
          <Link to="/admin/audit">Nhật ký quản trị</Link>
        </div>
      </section>
    </>
  );
}
