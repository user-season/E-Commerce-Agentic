import { ArrowRight, Star, TrendingUp } from "lucide-react";
import { Link } from "react-router";
import type { SellerAnalyticsRead } from "../../../lib/api";
import { vnd } from "../../../data/store";

interface SellerInsightsPanelsProps {
  analytics: SellerAnalyticsRead;
}

const ORDER_STATUS_META: { key: string; label: string; tone: string }[] = [
  { key: "PENDING", label: "Chờ xác nhận", tone: "amber" },
  { key: "CONFIRMED", label: "Đã xác nhận", tone: "blue" },
  { key: "PROCESSING", label: "Đang chuẩn bị", tone: "indigo" },
  { key: "SHIPPED", label: "Đang giao", tone: "sky" },
  { key: "DELIVERED", label: "Đã giao thành công", tone: "teal" },
  { key: "CANCELLED", label: "Đã hủy", tone: "danger" },
];

const PRODUCT_STATUS_META: { key: string; label: string; tone: string }[] = [
  { key: "approved", label: "Đang hiển thị (Đã duyệt)", tone: "teal" },
  { key: "pending", label: "Đang chờ kiểm duyệt", tone: "amber" },
  { key: "draft", label: "Bản nháp chưa gửi", tone: "neutral" },
  { key: "rejected", label: "Bị từ chối cần sửa", tone: "danger" },
];

export function SellerInsightsPanels({ analytics }: SellerInsightsPanelsProps) {
  const totalOrders = Math.max(1, analytics.total_orders);
  const totalProducts = Object.values(analytics.products_by_status).reduce(
    (sum, value) => sum + value,
    0,
  );
  const safeTotalProducts = Math.max(1, totalProducts);
  const maxTopRevenue = Math.max(
    1,
    ...analytics.top_products.map((item) => Number(item.revenue) || 0),
  );
  const rejectedCount = analytics.products_by_status.rejected ?? 0;

  return (
    <>
      <div className="sd-grid-2">
        <section className="sd-panel" aria-label="Phễu trạng thái đơn hàng">
          <div className="sd-panel-head">
            <div>
              <h3>Phễu xử lý đơn hàng</h3>
              <p className="sd-panel-sub">
                Tổng {analytics.total_orders.toLocaleString("vi-VN")} đơn trong{" "}
                {analytics.period_days} ngày
              </p>
            </div>
            <Link className="sd-inline-link" to="/seller/orders">
              Chi tiết <ArrowRight size={14} />
            </Link>
          </div>
          <div className="sd-bar-list">
            {ORDER_STATUS_META.map((item) => {
              const count = analytics.orders_by_status[item.key] ?? 0;
              const pct = analytics.total_orders > 0 ? Math.round((count / totalOrders) * 100) : 0;
              return (
                <div className="sd-bar-row" key={item.key}>
                  <div className="sd-bar-meta">
                    <span>{item.label}</span>
                    <strong>
                      {count.toLocaleString("vi-VN")} ({pct}%)
                    </strong>
                  </div>
                  <div className="sd-bar-track">
                    <div
                      className={`sd-bar-fill ${item.tone}`}
                      style={{ width: `${count > 0 ? Math.max(4, pct) : 0}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="sd-panel" aria-label="Sức khỏe danh mục sản phẩm">
          <div className="sd-panel-head">
            <div>
              <h3>Sức khỏe danh mục sản phẩm</h3>
              <p className="sd-panel-sub">
                Tổng {totalProducts.toLocaleString("vi-VN")} sản phẩm của gian hàng
              </p>
            </div>
            <Link className="sd-inline-link" to="/seller/products">
              Xem danh mục <ArrowRight size={14} />
            </Link>
          </div>
          <div className="sd-bar-list">
            {PRODUCT_STATUS_META.map((item) => {
              const count = analytics.products_by_status[item.key] ?? 0;
              const pct = totalProducts > 0 ? Math.round((count / safeTotalProducts) * 100) : 0;
              return (
                <div className="sd-bar-row" key={item.key}>
                  <div className="sd-bar-meta">
                    <span>{item.label}</span>
                    <strong>
                      {count.toLocaleString("vi-VN")} ({pct}%)
                    </strong>
                  </div>
                  <div className="sd-bar-track">
                    <div
                      className={`sd-bar-fill ${item.tone}`}
                      style={{ width: `${count > 0 ? Math.max(4, pct) : 0}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          {rejectedCount > 0 && (
            <div className="sd-inline-callout danger">
              <span>
                Có <strong>{rejectedCount} sản phẩm bị từ chối</strong>. Kiểm tra lý do kiểm duyệt
                và cập nhật lại thông tin để gửi duyệt lại.
              </span>
              <Link to="/seller/products">Xử lý ngay →</Link>
            </div>
          )}
        </section>
      </div>

      <div className="sd-grid-2">
        <section className="sd-panel" aria-label="Top sản phẩm bán chạy">
          <div className="sd-panel-head">
            <div className="sd-panel-title-row">
              <span className="sd-panel-icon teal">
                <TrendingUp size={16} />
              </span>
              <div>
                <h3>Top sản phẩm bán chạy</h3>
                <p className="sd-panel-sub">Tính trên các đơn đã giao trong {analytics.period_days} ngày</p>
              </div>
            </div>
          </div>

          {analytics.top_products.length === 0 ? (
            <div className="sd-empty-inline">
              Chưa có sản phẩm bán ra từ đơn đã giao trong giai đoạn này.
            </div>
          ) : (
            <div className="sd-rank-list">
              {analytics.top_products.map((product, index) => {
                const revenue = Number(product.revenue) || 0;
                const widthPct = Math.max(6, Math.round((revenue / maxTopRevenue) * 100));
                return (
                  <div className="sd-rank-item" key={product.product_id}>
                    <div className="sd-rank-head">
                      <span className="sd-rank-num">#{index + 1}</span>
                      <Link
                        className="sd-product-link"
                        to={`/seller/products/${product.product_id}/edit`}
                      >
                        {product.product_name}
                      </Link>
                      <span className="sd-rank-revenue">{vnd(revenue)}</span>
                    </div>
                    <div className="sd-rank-sub">
                      <span>Đã bán {product.units_sold.toLocaleString("vi-VN")} sản phẩm</span>
                    </div>
                    <div className="sd-bar-track">
                      <div className="sd-bar-fill teal" style={{ width: `${widthPct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        <section className="sd-panel" aria-label="Sản phẩm cần cải thiện đánh giá">
          <div className="sd-panel-head">
            <div className="sd-panel-title-row">
              <span className="sd-panel-icon amber">
                <Star size={16} />
              </span>
              <div>
                <h3>Sản phẩm cần cải thiện đánh giá</h3>
                <p className="sd-panel-sub">Ưu tiên phản hồi khách hàng và cải thiện chất lượng</p>
              </div>
            </div>
            <Link className="sd-inline-link" to="/seller/reviews">
              Xem đánh giá <ArrowRight size={14} />
            </Link>
          </div>

          {analytics.lowest_rated_products.length === 0 ? (
            <div className="sd-empty-inline">
              Chưa có dữ liệu đánh giá sản phẩm trong gian hàng.
            </div>
          ) : (
            <div className="table-scroll">
              <table className="workspace-table sd-compact-table">
                <thead>
                  <tr>
                    <th>Sản phẩm</th>
                    <th>Điểm TB</th>
                    <th>Lượt đánh giá</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.lowest_rated_products.map((item) => (
                    <tr key={item.product_id}>
                      <td>
                        <strong>{item.product_name}</strong>
                      </td>
                      <td>
                        <span
                          className={`sd-badge ${
                            item.average_rating < 3.5
                              ? "danger"
                              : item.average_rating < 4.2
                                ? "warn"
                                : "good"
                          }`}
                        >
                          ★ {item.average_rating.toFixed(2)}
                        </span>
                      </td>
                      <td>{item.review_count.toLocaleString("vi-VN")}</td>
                      <td>
                        <Link
                          className="sd-inline-link"
                          to={`/seller/products/${item.product_id}/edit`}
                        >
                          Kiểm tra
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
