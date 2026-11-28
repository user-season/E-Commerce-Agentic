import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { ArrowRight, CheckCircle2, PackageCheck } from "lucide-react";
import { ApiError, ordersService } from "../lib/api";
import type { OrderDetail } from "../lib/api/services/ordersService";
import { vnd } from "../data/store";
import { useErrorToast } from "../lib/toast";

const STATUS_LABELS: Record<string, string> = {
  PENDING: "Chờ xác nhận",
  CONFIRMED: "Đã xác nhận",
  PROCESSING: "Đang chuẩn bị hàng",
  SHIPPED: "Đang giao",
  DELIVERED: "Đã giao",
  CANCELLED: "Đã hủy",
};

function formatAddress(address: Record<string, unknown>): string {
  return [
    address.recipient_name,
    address.recipient_phone,
    address.address_line,
    address.ward,
    address.district,
    address.province,
  ]
    .filter((part): part is string => typeof part === "string" && part.length > 0)
    .join(" · ");
}

export default function OrderSuccessPage() {
  const { orderId } = useParams();
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useErrorToast(error, { id: "order-success-load-error" });

  useEffect(() => {
    if (!orderId) {
      setError("Không tìm thấy mã đơn hàng.");
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setOrder(null);
    setError(null);
    ordersService
      .getOrder(orderId)
      .then((result) => {
        if (active) setOrder(result);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setError(
          cause instanceof ApiError
            ? cause.message
            : "Không thể tải thông tin đơn hàng. Vui lòng thử lại.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [orderId]);

  return (
    <main className="checkout-page container">
      <div className="checkout-success" aria-live="polite">
        {loading ? (
          <>
            <PackageCheck size={46} />
            <h1>Đang tải đơn hàng…</h1>
            <p>Vui lòng chờ trong giây lát.</p>
          </>
        ) : order ? (
          <>
            <CheckCircle2 size={57} />
            <span className="eyebrow">NAOH · ĐẶT HÀNG THÀNH CÔNG</span>
            <h1>Đơn hàng đã được ghi nhận!</h1>
            <p>
              Mã đơn hàng: <strong>{order.order.order_number}</strong>
            </p>
            <p>
              Trạng thái: <strong>{STATUS_LABELS[order.order.status] ?? order.order.status}</strong>
              <br />
              {order.shop_orders.reduce((count, part) => count + part.items.length, 0)} SKU · Tổng tiền: {" "}
              <strong>{vnd(Number(order.order.total_amount))}</strong>
            </p>

            {formatAddress(order.shipping_address) && (
              <p>
                Địa chỉ nhận hàng: <strong>{formatAddress(order.shipping_address)}</strong>
              </p>
            )}

            <div className="confirmation-items">
              {order.shop_orders.flatMap((part) =>
                part.items.map((item) => (
                  <div key={item.id}>
                    <span>
                      <b>{item.product_name}</b>
                      <small>
                        {item.sku_snapshot}
                        {Object.entries(item.attributes_snapshot ?? {}).map(
                          ([key, value]) => ` · ${key}: ${value}`,
                        )}{" "}
                        × {item.quantity}
                      </small>
                    </span>
                    <strong>{vnd(Number(item.total_amount))}</strong>
                  </div>
                )),
              )}
            </div>

            <p>Đơn hàng sử dụng phương thức thanh toán khi nhận hàng (COD).</p>
            <div className="actions">
              <Link to="/account/orders" className="checkout-submit">
                Theo dõi đơn hàng <ArrowRight size={17} />
              </Link>
              <Link to="/products" className="mini-link">
                Tiếp tục mua sắm
              </Link>
            </div>
          </>
        ) : (
          <>
            <PackageCheck size={46} />
            <h1>Không thể tải đơn hàng</h1>
            <p role="alert">{error ?? "Không tìm thấy đơn hàng này."}</p>
            <div className="actions">
              <Link to="/account/orders" className="checkout-submit">
                Đến lịch sử đơn hàng <ArrowRight size={17} />
              </Link>
              <Link to="/products" className="mini-link">
                Khám phá sản phẩm
              </Link>
            </div>
          </>
        )}
      </div>
    </main>
  );
}
