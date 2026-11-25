import {
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Boxes,
  Clock,
  DollarSign,
  MessageSquare,
  PackagePlus,
  RefreshCw,
  Settings,
  ShoppingBag,
  Star,
  Store,
  Tag,
  TrendingUp,
  Users,
} from "lucide-react";
import { Link } from "react-router";
import { PageHeading } from "../../features/marketplace/components/WorkspaceLayout";
import { SellerActionPanels } from "../../features/seller-dashboard/components/SellerActionPanels";
import { SellerInsightsPanels } from "../../features/seller-dashboard/components/SellerInsightsPanels";
import { SellerRevenueChart } from "../../features/seller-dashboard/components/SellerRevenueChart";
import {
  useSellerDashboard,
  type SellerDayWindow,
} from "../../features/seller-dashboard/hooks/useSellerDashboard";
import { vnd } from "../../data/store";
import "../../styles/seller-dashboard.css";

const DAY_OPTIONS: { value: SellerDayWindow; label: string }[] = [
  { value: 7, label: "7 ngày" },
  { value: 30, label: "30 ngày" },
  { value: 90, label: "90 ngày" },
];

const SHOP_STATUS_LABELS: Record<string, string> = {
  active: "Đang hoạt động",
  approved: "Đang hoạt động",
  pending: "Chờ duyệt",
  suspended: "Tạm khóa",
  inactive: "Ngưng hoạt động",
};

function GrowthBadge({ value }: { value: number | null }) {
  if (value === null) {
    return <span className="sd-growth-pill flat">Kỳ mới</span>;
  }
  if (value > 0) {
    return (
      <span className="sd-growth-pill up">
        <ArrowUpRight size={12} />+{value.toFixed(1)}%
      </span>
    );
  }
  if (value < 0) {
    return (
      <span className="sd-growth-pill down">
        <ArrowDownRight size={12} />
        {value.toFixed(1)}%
      </span>
    );
  }
  return <span className="sd-growth-pill flat">0.0%</span>;
}

export default function SellerOverviewPage() {
  const {
    shops,
    activeShop,
    selectedShopId,
    setSelectedShopId,
    shopsLoading,
    shopsError,
    days,
    setDays,
    analytics,
    lowStock,
    pendingOrders,
    pendingOrdersTotal,
    dashboardLoading,
    analyticsError,
    lowStockError,
    pendingOrdersError,
    workingOrderId,
    workingVariantId,
    feedback,
    clearFeedback,
    refresh,
    confirmOrder,
    restockVariant,
  } = useSellerDashboard();

  const inProgressOrdersCount = analytics
    ? (analytics.orders_by_status.PENDING ?? 0) +
      (analytics.orders_by_status.CONFIRMED ?? 0) +
      (analytics.orders_by_status.PROCESSING ?? 0)
    : 0;
  const approvedProductsCount = analytics?.products_by_status.approved ?? 0;
  const rejectedProductsCount = analytics?.products_by_status.rejected ?? 0;
  const shopIsActive = activeShop?.status === "active";

  const alerts: string[] = [];
  if (activeShop?.is_on_vacation) {
    alerts.push("Gian hàng đang bật chế độ tạm nghỉ (Vacation Mode).");
  }
  if (pendingOrdersTotal > 0) {
    alerts.push(`${pendingOrdersTotal} đơn hàng đang chờ xác nhận.`);
  }
  if (analytics && analytics.low_stock_variant_count > 0) {
    alerts.push(`${analytics.low_stock_variant_count} SKU sắp hết hàng (≤ 5).`);
  }
  if (rejectedProductsCount > 0) {
    alerts.push(`${rejectedProductsCount} sản phẩm bị từ chối kiểm duyệt.`);
  }

  return (
    <div className="sd-page">
      <PageHeading
        eyebrow="SELLER CENTER"
        title="Dashboard gian hàng"
        description="Theo dõi doanh thu, đơn hàng, tồn kho và xử lý nhanh các tác vụ ưu tiên theo dữ liệu thực tế."
      />

      {shopsLoading ? (
        <div className="workspace-card" role="status">
          <p>Đang tải thông tin gian hàng...</p>
        </div>
      ) : shopsError ? (
        <div className="workspace-card" role="alert">
          <p>{shopsError}</p>
          <div className="actions">
            <button type="button" className="sd-btn" onClick={refresh}>
              <RefreshCw size={14} /> Thử lại
            </button>
          </div>
        </div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <h3>Bạn chưa có gian hàng nào</h3>
          <p>
            Tài khoản của bạn chưa sở hữu gian hàng đang hoạt động. Vui lòng nộp hồ sơ đăng ký để
            được ban quản trị xét duyệt.
          </p>
          <div className="actions" style={{ marginTop: 16 }}>
            <Link className="btn btn-dark" to="/seller/register">
              Đăng ký mở gian hàng ngay →
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="sd-toolbar">
            <div className="sd-toolbar-left">
              {shops.length > 1 ? (
                <label className="sd-shop-picker">
                  <Store size={16} />
                  <select
                    aria-label="Chọn gian hàng"
                    value={selectedShopId}
                    onChange={(e) => setSelectedShopId(e.target.value)}
                  >
                    {shops.map((shop) => (
                      <option key={shop.id} value={shop.id}>
                        {shop.name}
                      </option>
                    ))}
                  </select>
                </label>
              ) : (
                <span className="sd-shop-name-chip">
                  <Store size={16} />
                  {activeShop?.name}
                </span>
              )}

              {activeShop && (
                <span className={`sd-badge ${shopIsActive ? "good" : "warn"}`}>
                  {SHOP_STATUS_LABELS[activeShop.status] ?? activeShop.status}
                </span>
              )}
              {activeShop?.is_on_vacation && (
                <span className="sd-badge warn">Đang tạm nghỉ</span>
              )}
            </div>

            <div className="sd-toolbar-right">
              <div className="sd-segmented" role="group" aria-label="Khoảng thời gian thống kê">
                {DAY_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    className={days === opt.value ? "active" : ""}
                    onClick={() => setDays(opt.value)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              <button
                type="button"
                className="sd-btn"
                onClick={refresh}
                disabled={dashboardLoading}
              >
                <RefreshCw size={14} />
                {dashboardLoading ? "Đang tải…" : "Làm mới"}
              </button>
            </div>
          </div>

          {feedback && (
            <div
              className={`sd-banner ${feedback.kind}`}
              role={feedback.kind === "error" ? "alert" : "status"}
            >
              <div className="sd-banner-body">
                <strong>{feedback.text}</strong>
              </div>
              <button
                type="button"
                className="sd-banner-dismiss"
                onClick={clearFeedback}
                aria-label="Đóng thông báo"
              >
                Đóng
              </button>
            </div>
          )}

          {alerts.length > 0 && (
            <div className="sd-banner warn" role="note">
              <div className="sd-banner-body">
                <AlertTriangle size={16} />
                <span>
                  <strong>Cần chú ý:</strong> {alerts.join(" ")}
                </span>
              </div>
            </div>
          )}

          {dashboardLoading && !analytics ? (
            <div className="workspace-card" role="status">
              <p>Đang tổng hợp số liệu kinh doanh của gian hàng...</p>
            </div>
          ) : analyticsError ? (
            <div className="workspace-card" role="alert">
              <p>{analyticsError}</p>
              <div className="actions">
                <button type="button" className="sd-btn" onClick={refresh}>
                  <RefreshCw size={14} /> Thử lại
                </button>
              </div>
            </div>
          ) : analytics ? (
            <>
              <div className="sd-kpi-grid">
                <div className="sd-kpi-card">
                  <div className="sd-kpi-top">
                    <span className="sd-kpi-label">Doanh thu đã giao</span>
                    <span className="sd-kpi-icon">
                      <DollarSign size={16} />
                    </span>
                  </div>
                  <div className="sd-kpi-value-row">
                    <span className="sd-kpi-value">
                      {vnd(Number(analytics.revenue_delivered))}
                    </span>
                    <GrowthBadge value={analytics.revenue_growth_pct} />
                  </div>
                  <div className="sd-kpi-sub">
                    Đang xử lý: <strong>{vnd(Number(analytics.revenue_in_progress))}</strong>
                  </div>
                </div>

                <div className="sd-kpi-card">
                  <div className="sd-kpi-top">
                    <span className="sd-kpi-label">Tổng đơn hàng</span>
                    <span className="sd-kpi-icon slate">
                      <ShoppingBag size={16} />
                    </span>
                  </div>
                  <div className="sd-kpi-value-row">
                    <span className="sd-kpi-value">
                      {analytics.total_orders.toLocaleString("vi-VN")}
                    </span>
                    <GrowthBadge value={analytics.orders_growth_pct} />
                  </div>
                  <div className="sd-kpi-sub">
                    Giá trị đơn TB (AOV): <strong>{vnd(Number(analytics.average_order_value))}</strong>
                  </div>
                </div>

                <div
                  className={`sd-kpi-card ${
                    analytics.cancellation_rate > 0.15
                      ? "danger"
                      : inProgressOrdersCount > 0
                        ? "warn"
                        : ""
                  }`}
                >
                  <div className="sd-kpi-top">
                    <span className="sd-kpi-label">Đơn cần xử lý</span>
                    <span
                      className={`sd-kpi-icon ${
                        analytics.cancellation_rate > 0.15 ? "danger" : "amber"
                      }`}
                    >
                      <Clock size={16} />
                    </span>
                  </div>
                  <div className="sd-kpi-value-row">
                    <span className="sd-kpi-value">
                      {inProgressOrdersCount.toLocaleString("vi-VN")}
                    </span>
                  </div>
                  <div className="sd-kpi-sub">
                    Tỷ lệ hủy:{" "}
                    <strong>{(analytics.cancellation_rate * 100).toFixed(1)}%</strong> (
                    {analytics.orders_by_status.CANCELLED ?? 0} đơn)
                  </div>
                </div>

                <div
                  className={`sd-kpi-card ${
                    analytics.low_stock_variant_count > 0 ? "danger" : ""
                  }`}
                >
                  <div className="sd-kpi-top">
                    <span className="sd-kpi-label">SKU sắp hết hàng</span>
                    <span
                      className={`sd-kpi-icon ${
                        analytics.low_stock_variant_count > 0 ? "danger" : ""
                      }`}
                    >
                      <Boxes size={16} />
                    </span>
                  </div>
                  <div className="sd-kpi-value-row">
                    <span className="sd-kpi-value">
                      {analytics.low_stock_variant_count.toLocaleString("vi-VN")}
                    </span>
                  </div>
                  <div className="sd-kpi-sub">
                    Sản phẩm đang bán: <strong>{approvedProductsCount.toLocaleString("vi-VN")}</strong>
                  </div>
                </div>

                <div className="sd-kpi-card">
                  <div className="sd-kpi-top">
                    <span className="sd-kpi-label">Uy tín gian hàng</span>
                    <span className="sd-kpi-icon amber">
                      <Star size={16} />
                    </span>
                  </div>
                  <div className="sd-kpi-value-row">
                    <span className="sd-kpi-value">
                      {analytics.review_count > 0
                        ? `${analytics.average_rating.toFixed(2)} ★`
                        : "Chưa có"}
                    </span>
                  </div>
                  <div className="sd-kpi-sub">
                    Tổng <strong>{analytics.review_count.toLocaleString("vi-VN")}</strong> đánh giá
                    hiển thị
                  </div>
                </div>
              </div>

              <SellerRevenueChart series={analytics.daily_series} days={analytics.period_days} />
            </>
          ) : null}

          <SellerActionPanels
            shopActive={shopIsActive}
            pendingOrders={pendingOrders}
            pendingOrdersTotal={pendingOrdersTotal}
            pendingOrdersError={pendingOrdersError}
            lowStock={lowStock}
            lowStockError={lowStockError}
            loading={dashboardLoading}
            workingOrderId={workingOrderId}
            workingVariantId={workingVariantId}
            onConfirmOrder={confirmOrder}
            onRestockVariant={restockVariant}
          />

          {analytics && <SellerInsightsPanels analytics={analytics} />}

          <section className="sd-command-center" aria-label="Lối tắt điều hành gian hàng">
            <div className="sd-command-heading">
              <div>
                <span className="eyebrow">ĐIỀU HÀNH NHANH</span>
                <h3>Trung tâm thao tác gian hàng</h3>
              </div>
              <p>Đi thẳng tới các màn hình quản trị chi tiết</p>
            </div>
            <div className="sd-command-grid">
              <Link className="sd-command-card" to="/seller/products/new">
                <span className="sd-command-icon">
                  <PackagePlus size={18} />
                </span>
                <span>
                  <strong>Thêm sản phẩm mới</strong>
                  <small>Tạo bản nháp, biến thể SKU, ảnh và gửi duyệt</small>
                </span>
                <ArrowRight size={15} />
              </Link>
              <Link className="sd-command-card" to="/seller/products">
                <span className="sd-command-icon">
                  <Boxes size={18} />
                </span>
                <span>
                  <strong>Sản phẩm & Tồn kho</strong>
                  <small>Cập nhật tồn kho, xem lý do từ chối và trạng thái duyệt</small>
                </span>
                <ArrowRight size={15} />
              </Link>
              <Link className="sd-command-card" to="/seller/orders">
                <span className="sd-command-icon">
                  <ShoppingBag size={18} />
                </span>
                <span>
                  <strong>Quản lý đơn hàng</strong>
                  <small>Xác nhận, chuẩn bị hàng và bàn giao vận chuyển</small>
                </span>
                <ArrowRight size={15} />
              </Link>
              <Link className="sd-command-card" to="/seller/messages">
                <span className="sd-command-icon">
                  <MessageSquare size={18} />
                </span>
                <span>
                  <strong>Hộp thư khách hàng</strong>
                  <small>Phản hồi tư vấn và câu hỏi từ người mua</small>
                </span>
                <ArrowRight size={15} />
              </Link>
              <Link className="sd-command-card" to="/seller/vouchers">
                <span className="sd-command-icon">
                  <Tag size={18} />
                </span>
                <span>
                  <strong>Voucher gian hàng</strong>
                  <small>Tạo mã giảm giá thúc đẩy tỷ lệ chuyển đổi</small>
                </span>
                <ArrowRight size={15} />
              </Link>
              <Link className="sd-command-card" to="/seller/shop">
                <span className="sd-command-icon">
                  <Settings size={18} />
                </span>
                <span>
                  <strong>Cài đặt gian hàng</strong>
                  <small>Chỉnh sửa thông tin shop và chế độ tạm nghỉ</small>
                </span>
                <ArrowRight size={15} />
              </Link>
            </div>
            <div className="sd-command-footer">
              <Link to="/seller/reviews">
                <TrendingUp size={13} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                Đánh giá & phản hồi
              </Link>
              <Link to="/seller/returns">Yêu cầu đổi trả</Link>
              <Link to="/seller/staff">
                <Users size={13} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                Nhân viên & phân quyền
              </Link>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
