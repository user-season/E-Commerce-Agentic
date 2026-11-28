import { useEffect, useState } from "react";
import { CustomerReviewWorkspace } from "../../features/reviews/CustomerReviewWorkspace";
import { Link, useParams } from "react-router";
import { useAuth } from "../../app/providers/AuthProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { vnd } from "../../data/store";
import { ordersService, reviewsService, ApiError } from "../../lib/api";
import { useOrders, useOrderDetail } from "../../hooks/useOrders";
import {
  PageHeading,
  Pill,
  Empty,
  Field,
  uid,
} from "../../features/marketplace/components/WorkspaceLayout";
import { toast, useErrorToast } from "../../lib/toast";

const ORDER_STATUS_LABELS: Record<string, string> = {
  PENDING: "Chờ xác nhận",
  CONFIRMED: "Đã xác nhận",
  PROCESSING: "Đang chuẩn bị hàng",
  SHIPPED: "Đang giao",
  DELIVERED: "Đã giao",
  COMPLETED: "Hoàn tất",
  IN_PROGRESS: "Đang xử lý",
  CANCELLED: "Đã hủy",
};

function orderStatusLabel(status: string) {
  return ORDER_STATUS_LABELS[status] ?? status;
}

function formatShippingAddress(address: Record<string, unknown>) {
  return [
    address.recipient_name,
    address.recipient_phone,
    address.address_line,
    address.ward,
    address.district,
    address.province,
  ]
    .filter(
      (part): part is string => typeof part === "string" && part.length > 0,
    )
    .join(" · ");
}

export function OrdersPage() {
  const auth = useAuth();
  const { orders, page, totalPages, loading, error, setPage } = useOrders(auth.isAuthenticated);
  useErrorToast(error, { id: "customer-orders-load-error" });
  return (
    <>
      <PageHeading
        title="Đơn hàng của tôi"
        description="Xem trạng thái và chi tiết các đơn hàng đã đặt."
      />
      {loading || auth.status === "loading" ? (
        <p role="status">Đang tải đơn hàng…</p>
      ) : error ? (
        <Empty
          title="Chưa thể tải danh sách đơn hàng"
          detail="Vui lòng tải lại trang hoặc thử lại sau ít phút."
        />
      ) : !orders.length ? (
        <Empty
          title="Bạn chưa đặt đơn hàng nào"
          detail="Các đơn đã tạo sẽ xuất hiện tại đây."
        />
      ) : (
        <div className="workspace-stack">
          {orders.map((order) => (
            <article className="workspace-card" key={order.id}>
              <div className="workspace-row">
                <strong>{order.order_number}</strong>
                <Pill status={orderStatusLabel(order.status)} />
              </div>
              <div className="order-line">
                <div>
                  <strong>{order.items.length} sản phẩm</strong>
                  {order.items.slice(0, 3).map((item) => (
                    <p key={`${item.product_id}-${item.sku_snapshot}`}>
                      {item.product_name} · Mã SP: {item.sku_snapshot} · SL: {item.quantity}
                    </p>
                  ))}
                  {order.items.length > 3 && <p>và {order.items.length - 3} sản phẩm khác</p>}
                </div>
              </div>
              <div className="workspace-row">
                <b>{vnd(Number(order.total_amount))}</b>
                <Link to={`/account/orders/${order.id}`} className="mini-link">
                  Chi tiết đơn →
                </Link>
              </div>
            </article>
          ))}
          {totalPages > 1 && <nav aria-label="Phân trang đơn hàng" className="workspace-row">
            <button type="button" disabled={page <= 1 || loading} onClick={() => setPage(page - 1)}>Trước</button>
            <span>{page}/{totalPages}</span>
            <button type="button" disabled={page >= totalPages || loading} onClick={() => setPage(page + 1)}>Tiếp</button>
          </nav>}
        </div>
      )}
    </>
  );
}

export function OrderDetailAccountPage() {
  const { id } = useParams();
  const auth = useAuth();
  const { order, loading, error, refetch } = useOrderDetail(
    id,
    auth.isAuthenticated,
  );
  useErrorToast(error, { id: "customer-order-detail-error" });
  const [workingPartId, setWorkingPartId] = useState<string | null>(null);
  const [reviewedItemIds, setReviewedItemIds] = useState<Set<string>>(
    () => new Set(),
  );

  const hasDeliveredPart = Boolean(
    order?.shop_orders.some((part) => part.order.status === "DELIVERED"),
  );

  useEffect(() => {
    if (!auth.isAuthenticated || !hasDeliveredPart) {
      setReviewedItemIds(new Set());
      return;
    }
    let cancelled = false;
    reviewsService
      .listMyReviews()
      .then((reviews) => {
        if (!cancelled) {
          setReviewedItemIds(
            new Set(reviews.map((review) => review.order_item_id)),
          );
        }
      })
      .catch(() => {
        // Keep order detail usable even if review lookup fails transiently.
      });
    return () => {
      cancelled = true;
    };
  }, [auth.isAuthenticated, hasDeliveredPart, order?.order.id]);

  const transitionPart = async (
    partId: string,
    action: "cancel" | "received",
  ) => {
    setWorkingPartId(partId);
    try {
      if (action === "cancel") await ordersService.cancelShopOrder(partId);
      else await ordersService.confirmReceived(partId);
      toast.success(
        action === "cancel"
          ? "Đã hủy phần đơn hàng thành công."
          : "Đã xác nhận nhận hàng thành công.",
      );
      refetch();
    } catch (cause) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Không thể cập nhật trạng thái đơn hàng.",
      );
    } finally {
      setWorkingPartId(null);
    }
  };

  if (loading || auth.status === "loading") {
    return <p role="status">Đang tải chi tiết đơn hàng…</p>;
  }
  if (error || !order) {
    return (
      <>
        <PageHeading title="Chi tiết đơn hàng" />
        <Empty
          title="Không tìm thấy đơn hàng"
          detail={
            error ?? "Đơn hàng không tồn tại hoặc bạn không có quyền xem."
          }
        />
      </>
    );
  }

  const address = formatShippingAddress(order.shipping_address);
  return (
    <>
      <PageHeading
        title={`Đơn hàng ${order.order.order_number}`}
        description="Chi tiết sản phẩm, địa chỉ giao hàng và trạng thái xử lý."
      />
      <div className="workspace-card">
        <div className="workspace-row">
          <Pill status={orderStatusLabel(order.order.status)} />
          <b>{vnd(Number(order.order.total_amount))}</b>
        </div>
        {address && <p>Địa chỉ nhận hàng: {address}</p>}
        {order.shop_orders.map((part) => (
          <section key={part.order.id}>
            <div className="workspace-row">
              <strong>
                Cửa hàng: <Link to={`/shops/${part.order.shop_id}`}>{part.shop_name}</Link>
              </strong>
              <Link className="mini-link" to={`/shops/${part.order.shop_id}`}>
                Xem cửa hàng →
              </Link>
              <Pill status={orderStatusLabel(part.order.status)} />
            </div>
            {part.items.map((item) => {
              const isDelivered = part.order.status === "DELIVERED";
              const isReviewed = reviewedItemIds.has(item.id);
              return (
                <div className="order-line" key={item.id}>
                  <div>
                    <strong><Link to={`/products/${item.product_id}`}>{item.product_name}</Link></strong>
                    <p>
                      Mã sản phẩm: {item.sku_snapshot}
                      {Object.entries(item.attributes_snapshot ?? {}).map(
                        ([key, value]) => ` · ${key}: ${value}`,
                      )}{" "}
                      · SL: {item.quantity}
                    </p>
                  </div>
                  <div className="order-line-right">
                    <b>{vnd(Number(item.total_amount))}</b>
                    {isDelivered && (
                      <Link
                        className="mini-link"
                        to={
                          isReviewed
                            ? `/products/${item.product_id}?tab=reviews`
                            : `/products/${item.product_id}?tab=reviews&orderItemId=${item.id}`
                        }
                      >
                        {isReviewed ? "Đã đánh giá" : "Đánh giá sản phẩm →"}
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
            <div className="actions">
              {["PENDING", "CONFIRMED"].includes(part.order.status) && (
                <button
                  className="btn btn-dark"
                  disabled={workingPartId !== null}
                  onClick={() => {
                    if (
                      window.confirm("Bạn có chắc muốn hủy phần đơn hàng này?")
                    ) {
                      void transitionPart(part.order.id, "cancel");
                    }
                  }}
                >
                  {workingPartId === part.order.id ? "Đang xử lý…" : "Hủy đơn"}
                </button>
              )}
              {part.order.status === "SHIPPED" && (
                <button
                  className="btn btn-dark"
                  disabled={workingPartId !== null}
                  onClick={() => void transitionPart(part.order.id, "received")}
                >
                  {workingPartId === part.order.id
                    ? "Đang xử lý…"
                    : "Xác nhận đã nhận"}
                </button>
              )}
            </div>
          </section>
        ))}
        <p>Phương thức thanh toán: COD</p>
      </div>
    </>
  );
}
export function ReturnsPage() {
  const shop = useShop(),
    m = useMarketplace(),
    auth = useAuth();
  const [orderId, setOrderId] = useState(""),
    [productId, setProductId] = useState(""),
    [reason, setReason] = useState("Sản phẩm lỗi"),
    [details, setDetails] = useState(""),
    [evidence, setEvidence] = useState("");
  const orders = shop
    .getDemoOrders()
    .filter((o) => m.orderStatuses[o.id] !== "Đã hủy");
  const selected = orders.find((o) => o.id === orderId);
  return (
    <>
      <PageHeading
        title="Đổi trả & hoàn tiền"
        description="Tạo yêu cầu, đính kèm tên file bằng chứng và theo dõi quyết định."
      />
      <div className="workspace-card workspace-form">
        <h3>Tạo yêu cầu đổi trả</h3>
        <Field label="Đơn hàng">
          <select
            value={orderId}
            onChange={(e) => {
              setOrderId(e.target.value);
              setProductId("");
            }}
          >
            <option value="">Chọn đơn</option>
            {orders.map((o) => (
              <option key={o.id} value={o.id}>
                {o.id}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Sản phẩm">
          <select
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
          >
            <option value="">Chọn sản phẩm</option>
            {selected?.lines.map((l) => (
              <option key={l.key} value={l.productId}>
                {l.product.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Lý do">
          <select value={reason} onChange={(e) => setReason(e.target.value)}>
            {["Sản phẩm lỗi", "Sai hàng", "Thiếu hàng", "Hư hỏng khi giao"].map(
              (x) => (
                <option key={x}>{x}</option>
              ),
            )}
          </select>
        </Field>
        <Field label="Mô tả">
          <textarea
            rows={3}
            value={details}
            onChange={(e) => setDetails(e.target.value)}
          />
        </Field>
        <Field label="Ảnh bằng chứng (chỉ ghi tên file demo)">
          <input
            type="file"
            accept="image/*,video/*"
            onChange={(e) => setEvidence(e.target.files?.[0]?.name ?? "")}
          />
        </Field>
        <button
          className="btn btn-dark"
          disabled={!orderId || !productId}
          onClick={() => {
            m.setReturns((v) => [
              {
                id: uid(),
                orderId,
                productId: Number(productId),
                reason,
                details,
                evidence,
                status: "requested",
                customerEmail: auth.user?.email,
                createdAt: new Date().toISOString(),
              },
              ...v,
            ]);
            toast.success("Đã gửi yêu cầu đổi trả demo");
            setOrderId("");
            setDetails("");
          }}
        >
          Gửi yêu cầu
        </button>
      </div>
      <div className="workspace-stack">
        {m.returns
          .filter(
            (r) => !r.customerEmail || r.customerEmail === auth.user?.email,
          )
          .map((r) => (
            <div className="workspace-card" key={r.id}>
              <div className="workspace-row">
                <strong>
                  {r.orderId} · {r.reason}
                </strong>
                <Pill status={r.status} />
              </div>
              <p>
                {r.details || "Không có mô tả"}{" "}
                {r.evidence && `· Bằng chứng: ${r.evidence}`}
              </p>
            </div>
          ))}
      </div>
    </>
  );
}
export function CustomerReviewsPage() {
  const auth = useAuth();
  return <CustomerReviewWorkspace key={auth.user?.id ?? "anonymous"} />;
}
