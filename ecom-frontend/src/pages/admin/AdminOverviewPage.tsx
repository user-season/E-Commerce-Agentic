import { useEffect, useState } from "react";
import { Link } from "react-router";
import { adminService, type AdminDashboard } from "../../lib/api";
import { Metric, PageHeading } from "../../features/marketplace/components/WorkspaceLayout";

export default function AdminOverviewPage() {
  const [metrics, setMetrics] = useState<AdminDashboard | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminService
      .getDashboard()
      .then((data) => setMetrics(data))
      .catch(() =>
        setMetrics({
          users: 0,
          shops: 0,
          products: 0,
          orders: 0,
          pending_products: 0,
        }),
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <>
      <PageHeading
        eyebrow="HỆ THỐNG QUẢN TRỊ"
        title="Dashboard toàn sàn"
        description="Thống kê dữ liệu thực tế được truy vấn trực tiếp từ cơ sở dữ liệu."
      />
      {loading ? (
        <div className="workspace-card"><p>Đang tải số liệu thống kê...</p></div>
      ) : (
        <>
          <div className="workspace-metrics">
            <Metric
              label="Người dùng trong DB"
              value={metrics?.users ?? 0}
              subtitle="Tài khoản khách hàng & nhân sự"
            />
            <Metric
              label="Gian hàng trong DB"
              value={metrics?.shops ?? 0}
              subtitle="Cửa hàng đã tạo"
            />
            <Metric
              label="Tổng đơn hàng"
              value={metrics?.orders ?? 0}
              subtitle="Đơn hàng ghi nhận trong DB"
            />
            <Metric
              label="Sản phẩm trên sàn"
              value={metrics?.products ?? 0}
              subtitle="Sản phẩm trong cơ sở dữ liệu"
            />
          </div>
          <div className="workspace-metrics">
            <Metric
              label="Sản phẩm chờ kiểm duyệt"
              value={metrics?.pending_products ?? 0}
              subtitle="Cần quản trị viên phê duyệt"
            />
          </div>
        </>
      )}
      <div className="workspace-card">
        <h3>Lối tắt thao tác quản trị</h3>
        <div className="actions">
          <Link to="/admin/moderation">Kiểm duyệt sản phẩm →</Link>
          <Link to="/admin/seller-approvals">Duyệt hồ sơ gian hàng →</Link>
          <Link to="/admin/customers">Quản lý người dùng →</Link>
          <Link to="/admin/sellers">Quản lý gian hàng →</Link>
          <Link to="/admin/audit">Nhật ký kiểm toán →</Link>
        </div>
      </div>
    </>
  );
}
