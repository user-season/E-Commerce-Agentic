import { useEffect, useState } from "react";
import { Link } from "react-router";
import { sellerService, type ShopRead } from "../../lib/api";
import { Metric, PageHeading, Pill } from "../../features/marketplace/components/WorkspaceLayout";

export default function SellerOverviewPage() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  const activeShop = shops[0];

  return (
    <>
      <PageHeading
        eyebrow="SELLER CENTER"
        title="Tổng quan gian hàng"
        description="Quản lý tình hình hoạt động của gian hàng bạn sở hữu."
      />

      {loading ? (
        <div className="workspace-card"><p>Đang tải thông tin gian hàng...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <h3>Bạn chưa có gian hàng nào</h3>
          <p>
            Tài khoản của bạn chưa sở hữu gian hàng đang hoạt động. Vui lòng nộp hồ sơ
            đăng ký để được ban quản trị xét duyệt.
          </p>
          <div className="actions" style={{ marginTop: 16 }}>
            <Link className="btn btn-dark" to="/seller/register">
              Đăng ký mở gian hàng ngay →
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="workspace-metrics">
            <Metric label="Gian hàng sở hữu" value={shops.length} subtitle="Cửa hàng hoạt động" />
            <Metric label="Trạng thái" value={activeShop?.status === "approved" ? "Hoạt động" : activeShop?.status} subtitle="Kiểm duyệt hệ thống" />
          </div>

          <div className="workspace-card">
            <div className="workspace-row">
              <h3>{activeShop?.name}</h3>
              {activeShop && <Pill status={activeShop.status} />}
            </div>
            <p>{activeShop?.description || "Chưa có mô tả gian hàng."}</p>
            <div className="actions">
              <Link className="mini-link" to="/seller/products/new">
                + Thêm sản phẩm
              </Link>
              <Link className="mini-link" to="/seller/shop">
                Cài đặt gian hàng →
              </Link>
              <Link className="mini-link" to="/seller/orders">
                Xử lý đơn hàng →
              </Link>
            </div>
          </div>
        </>
      )}
    </>
  );
}
