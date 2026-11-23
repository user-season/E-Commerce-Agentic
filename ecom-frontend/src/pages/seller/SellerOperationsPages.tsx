import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { ApiError, sellerService, type ShopRead } from "../../lib/api";
import type {
  ConversationRead,
  ShopOrderRead,
} from "../../lib/api/services/sellerService";
import { mergeMessages } from "../../features/marketplace/utils/messages";
import { MessageHistoryButton } from "../../features/marketplace/components/MessageHistoryButton";
import { vnd } from "../../data/store";
import {
  Field,
  PageHeading,
  Pill,
  uid,
} from "../../features/marketplace/components/WorkspaceLayout";

const SELLER_STATUS_LABELS: Record<string, string> = {
  PENDING: "Chờ xác nhận",
  CONFIRMED: "Đã xác nhận",
  PROCESSING: "Đang chuẩn bị hàng",
  SHIPPED: "Đang giao",
  DELIVERED: "Đã giao",
  CANCELLED: "Đã hủy",
};

export function SellerOrdersPage() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [orders, setOrders] = useState<ShopOrderRead[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [workingId, setWorkingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const activeShop = shops[0];
  const refetchOrders = useCallback(() => setRefreshKey((key) => key + 1), []);

  useEffect(() => {
    let cancelled = false;
    sellerService.getMyShops().then((data) => {
      if (!cancelled) {
        setShops(data);
        if (!data.length) setLoading(false);
      }
    }).catch((cause: unknown) => {
      if (!cancelled) {
        setError(cause instanceof ApiError ? cause.message : "Không thể tải gian hàng.");
        setLoading(false);
      }
    });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!activeShop) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    sellerService.getShopOrders(activeShop.id, page).then((result) => {
      if (!cancelled) {
        if (result.total_pages > 0 && page > result.total_pages) {
          setPage(result.total_pages);
          return;
        }
        setOrders(result.items);
        setTotalPages(result.total_pages);
      }
    }).catch((cause: unknown) => {
      if (!cancelled) {
        setError(cause instanceof ApiError ? cause.message : "Không thể tải đơn hàng gian hàng.");
        setOrders([]);
      }
    }).finally(() => {
      if (!cancelled) setLoading(false);
    });
    return () => { cancelled = true; };
  }, [activeShop?.id, page, refreshKey]);

  const updateOrder = async (partId: string, action: "advance" | "cancel") => {
    setWorkingId(partId);
    setError(null);
    try {
      if (action === "cancel") await sellerService.cancelShopOrder(partId);
      else await sellerService.advanceShopOrder(partId);
      refetchOrders();
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : "Không thể cập nhật trạng thái đơn hàng.",
      );
    } finally {
      setWorkingId(null);
    }
  };

  return (
    <>
      <PageHeading
        title="Đơn hàng gian hàng"
        description="Xử lý xác nhận, chuẩn bị và giao hàng cho người mua."
      />
      {error && (
        <p role="alert" className="checkout-error">
          {error}
        </p>
      )}
      {loading ? (
        <div className="workspace-card">
          <p role="status">Đang tải danh sách đơn hàng...</p>
        </div>
      ) : error && shops.length === 0 ? (
        <div className="workspace-card">
          <p>
            Không thể xác định gian hàng để tải đơn hàng. Vui lòng thử tải lại
            trang.
          </p>
        </div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để quản lý đơn hàng.</p>
          <Link
            to="/seller/register"
            className="btn btn-dark"
            style={{ marginTop: 12, display: "inline-block" }}
          >
            Đăng ký mở gian hàng →
          </Link>
        </div>
      ) : orders.length === 0 ? (
        <div className="workspace-card">
          <p>Hiện chưa có đơn đặt hàng nào cho gian hàng {activeShop?.name}.</p>
        </div>
      ) : (
        <div className="workspace-stack">
          {orders.map((order) => (
            <article className="workspace-card" key={order.id}>
              <div className="workspace-row">
                <strong>Mã đơn: {order.order_number}</strong>
                <Pill
                  status={SELLER_STATUS_LABELS[order.status] ?? order.status}
                />
              </div>
              <p>
                Khách hàng: {order.customer_name} · {order.customer_email}
              </p>
              <p>
                Địa chỉ nhận hàng:{" "}
                {[
                  order.shipping_address.recipient_name,
                  order.shipping_address.recipient_phone,
                  order.shipping_address.address_line,
                  order.shipping_address.ward,
                  order.shipping_address.district,
                  order.shipping_address.province,
                ]
                  .filter(
                    (value): value is string =>
                      typeof value === "string" && value.length > 0,
                  )
                  .join(" · ")}
              </p>
              <div>
                {order.items.map((item) => (
                  <div className="order-line" key={item.id}>
                    <div>
                      <strong>{item.product_name}</strong>
                      <p>
                        Mã SP: {item.sku_snapshot} · SL: {item.quantity}
                      </p>
                    </div>
                    <b>{vnd(Number(item.total_amount))}</b>
                  </div>
                ))}
              </div>
              <div className="workspace-row">
                <span>Tạm tính</span>
                <b>{vnd(Number(order.subtotal_amount))}</b>
              </div>
              <div className="actions">
                {(
                  {
                    PENDING: "Xác nhận đơn",
                    CONFIRMED: "Bắt đầu chuẩn bị",
                    PROCESSING: "Xác nhận đã giao vận chuyển",
                  } as Record<string, string>
                )[order.status] && (
                  <button
                    className="btn btn-dark"
                    disabled={workingId !== null}
                    onClick={() => void updateOrder(order.id, "advance")}
                  >
                    {workingId === order.id
                      ? "Đang cập nhật…"
                      : (
                          {
                            PENDING: "Xác nhận đơn",
                            CONFIRMED: "Bắt đầu chuẩn bị",
                            PROCESSING: "Xác nhận đã giao vận chuyển",
                          } as Record<string, string>
                        )[order.status]}
                  </button>
                )}
                {["PENDING", "CONFIRMED", "PROCESSING"].includes(
                  order.status,
                ) && (
                  <button
                    disabled={workingId !== null}
                    onClick={() => {
                      if (
                        window.confirm(
                          `Bạn có chắc muốn hủy đơn ${order.order_number} của gian hàng?`,
                        )
                      ) {
                        void updateOrder(order.id, "cancel");
                      }
                    }}
                  >
                    {workingId === order.id ? "Đang cập nhật…" : "Hủy đơn"}
                  </button>
                )}
              </div>
            </article>
          ))}
          {totalPages > 1 && <nav aria-label="Phân trang đơn hàng gian hàng" className="workspace-row">
            <button type="button" disabled={page <= 1 || loading} onClick={() => setPage(page - 1)}>Trước</button>
            <span>{page}/{totalPages}</span>
            <button type="button" disabled={page >= totalPages || loading} onClick={() => setPage(page + 1)}>Tiếp</button>
          </nav>}
        </div>
      )}
    </>
  );
}

export function SellerReturnsPage() {
  const m = useMarketplace();
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [productsLoading, setProductsLoading] = useState(false);
  const [productsError, setProductsError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  const productIds = [...new Set(m.returns.map((ticket) => ticket.productId))];
  const missingIds = productIds.filter((id) => !m.products.some((product) => String(product.id) === String(id) && !product.summaryOnly));
  useEffect(() => {
    let active = true;
    if (!missingIds.length) {
      setProductsLoading(false);
      setProductsError(null);
      return () => { active = false; };
    }
    setProductsLoading(true);
    setProductsError(null);
    m.ensureProducts(missingIds).catch(() => {
      if (active) setProductsError("Không thể tải thông tin sản phẩm đổi trả. Vui lòng thử lại.");
    }).finally(() => {
      if (active) setProductsLoading(false);
    });
    return () => { active = false; };
  }, [m.ensureProducts, JSON.stringify(missingIds), retry]);

  const activeShop = shops[0];
  const returns = activeShop
    ? m.returns.filter((r) =>
        m.products.some(
          (p) => String(p.id) === String(r.productId) && p.sellerId === activeShop.id,
        ),
      )
    : [];

  return (
    <>
      <PageHeading
        title="Yêu cầu đổi trả"
        description="Xem bằng chứng khiếu nại, chấp nhận hoặc từ chối theo quy định."
      />

      {loading ? (
        <div className="workspace-card">
          <p>Đang tải yêu cầu đổi trả...</p>
        </div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để quản lý đổi trả.</p>
        </div>
      ) : productsLoading ? (
        <div className="workspace-card"><p role="status">Đang tải thông tin sản phẩm đổi trả...</p></div>
      ) : productsError ? (
        <div className="workspace-card" role="alert"><p>{productsError}</p><button type="button" onClick={() => setRetry((value) => value + 1)}>Thử lại</button></div>
      ) : returns.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có yêu cầu đổi trả nào từ khách hàng.</p>
        </div>
      ) : (
        returns.map((r) => (
          <div className="workspace-card" key={r.id}>
            <div className="workspace-row">
              <strong>
                {r.orderId} · {r.reason}
              </strong>
              <Pill status={r.status} />
            </div>
            <p>
              {r.details} {r.evidence && `· ${r.evidence}`}
            </p>
            <div className="actions">
              {r.status === "requested" && (
                <>
                  <button
                    className="btn btn-dark"
                    onClick={() =>
                      m.setReturns((x) =>
                        x.map((y) =>
                          y.id === r.id ? { ...y, status: "accepted" } : y,
                        ),
                      )
                    }
                  >
                    Chấp nhận
                  </button>
                  <button
                    onClick={() =>
                      m.setReturns((x) =>
                        x.map((y) =>
                          y.id === r.id ? { ...y, status: "rejected" } : y,
                        ),
                      )
                    }
                  >
                    Từ chối
                  </button>
                </>
              )}
              {r.status === "accepted" && (
                <button
                  onClick={() =>
                    m.setReturns((x) =>
                      x.map((y) =>
                        y.id === r.id ? { ...y, status: "refunded" } : y,
                      ),
                    )
                  }
                >
                  Đánh dấu đã hoàn tiền
                </button>
              )}
            </div>
          </div>
        ))
      )}
    </>
  );
}

export function SellerVoucherPage() {
  const m = useMarketplace();
  const s = useShop();
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [code, setCode] = useState("");
  const [discount, setDiscount] = useState("20000");
  const [minSpend, setMinSpend] = useState("200000");

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  const activeShop = shops[0];
  const vouchers = activeShop
    ? m.vouchers.filter((v) => v.shopId === activeShop.id)
    : [];

  const handleCreateVoucher = () => {
    if (!activeShop) return;
    if (m.vouchers.some((v) => v.code === code)) {
      return s.notify("Mã voucher đã tồn tại");
    }
    m.setVouchers((v) => [
      ...v,
      {
        id: uid(),
        code,
        discount: Number(discount),
        minSpend: Number(minSpend),
        active: true,
        shopId: activeShop.id,
        expires: "2026-12-31",
      },
    ]);
    setCode("");
    s.notify("Đã tạo mã giảm giá thành công");
  };

  return (
    <>
      <PageHeading
        title="Voucher gian hàng"
        description="Tạo và quản lý các mã giảm giá cho khách mua tại cửa hàng của bạn."
      />

      {loading ? (
        <div className="workspace-card">
          <p>Đang tải thông tin mã giảm giá...</p>
        </div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để phát hành voucher.</p>
        </div>
      ) : (
        <>
          <div className="workspace-card workspace-form">
            <h3>Tạo voucher mới</h3>
            <Field label="Mã voucher">
              <input
                placeholder="VD: GIAM20K"
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
              />
            </Field>
            <div className="form-two">
              <Field label="Giảm giá (VND)">
                <input
                  type="number"
                  min={1}
                  value={discount}
                  onChange={(e) => setDiscount(e.target.value)}
                />
              </Field>
              <Field label="Đơn tối thiểu (VND)">
                <input
                  type="number"
                  min={0}
                  value={minSpend}
                  onChange={(e) => setMinSpend(e.target.value)}
                />
              </Field>
            </div>
            <button
              className="btn btn-dark"
              disabled={!code.trim() || Number(discount) <= 0}
              onClick={handleCreateVoucher}
            >
              Tạo voucher
            </button>
          </div>

          <div className="workspace-card table-scroll">
            {vouchers.length === 0 ? (
              <p>Gian hàng chưa có voucher nào. Hãy tạo mã đầu tiên ở trên.</p>
            ) : (
              <table className="workspace-table">
                <thead>
                  <tr>
                    <th>Mã</th>
                    <th>Giảm</th>
                    <th>Điều kiện</th>
                    <th>Trạng thái</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {vouchers.map((v) => (
                    <tr key={v.id}>
                      <td>
                        <b>{v.code}</b>
                      </td>
                      <td>{vnd(v.discount)}</td>
                      <td>{vnd(v.minSpend)}</td>
                      <td>
                        <Pill status={v.active ? "active" : "suspended"} />
                      </td>
                      <td>
                        <button
                          onClick={() =>
                            m.setVouchers((a) =>
                              a.map((x) =>
                                x.id === v.id ? { ...x, active: !x.active } : x,
                              ),
                            )
                          }
                        >
                          {v.active ? "Tạm dừng" : "Kích hoạt"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </>
  );
}

export function SellerReviewsPage() {
  const m = useMarketplace();
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [productsLoading, setProductsLoading] = useState(false);
  const [productsError, setProductsError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const [replies, setReplies] = useState<Record<string, string>>({});

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  const productIds = [...new Set(m.reviews.map((review) => review.productId))];
  const missingIds = productIds.filter((id) =>
    !m.products.some(
      (product) => String(product.id) === String(id) && !product.summaryOnly,
    ),
  );
  useEffect(() => {
    let active = true;
    if (!missingIds.length) {
      setProductsLoading(false);
      setProductsError(null);
      return () => { active = false; };
    }
    setProductsLoading(true);
    setProductsError(null);
    m.ensureProducts(missingIds).catch(() => {
      if (active) {
        setProductsError(
          "Không thể tải thông tin sản phẩm đánh giá. Vui lòng thử lại.",
        );
      }
    }).finally(() => {
      if (active) setProductsLoading(false);
    });
    return () => { active = false; };
  }, [m.ensureProducts, JSON.stringify(missingIds), retry]);

  const activeShop = shops[0];
  const ownReviews = activeShop
    ? m.reviews.filter((r) =>
        m.products.some(
          (p) => String(p.id) === String(r.productId) && p.sellerId === activeShop.id,
        ),
      )
    : [];

  return (
    <>
      <PageHeading
        title="Đánh giá của khách hàng"
        description="Xem phản hồi và phản hồi đánh giá từ người mua."
      />

      {loading ? (
        <div className="workspace-card">
          <p>Đang tải đánh giá...</p>
        </div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào.</p>
        </div>
      ) : productsLoading ? (
        <div className="workspace-card"><p role="status">Đang tải thông tin sản phẩm đánh giá...</p></div>
      ) : productsError ? (
        <div className="workspace-card" role="alert"><p>{productsError}</p><button type="button" onClick={() => setRetry((value) => value + 1)}>Thử lại</button></div>
      ) : ownReviews.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có đánh giá nào cho sản phẩm thuộc gian hàng của bạn.</p>
        </div>
      ) : (
        <div className="workspace-stack">
          {ownReviews.map((r) => (
            <div className="workspace-card" key={r.id}>
              <div className="workspace-row">
                <b>
                  {m.products.find((p) => String(p.id) === String(r.productId))?.name ||
                    "Sản phẩm"}
                </b>
                <Pill status={r.status} />
              </div>
              <p>
                ★ {r.rating}/5 · {r.author}
              </p>
              <p>{r.comment}</p>
              {r.reply && <blockquote>Đã phản hồi: {r.reply}</blockquote>}
              <div className="actions">
                <input
                  placeholder="Phản hồi đánh giá..."
                  value={replies[r.id] ?? ""}
                  onChange={(e) =>
                    setReplies((s) => ({ ...s, [r.id]: e.target.value }))
                  }
                />
                <button
                  onClick={() => {
                    m.setReviews((x) =>
                      x.map((y) =>
                        y.id === r.id
                          ? { ...y, reply: replies[r.id] ?? "" }
                          : y,
                      ),
                    );
                    setReplies((s) => ({ ...s, [r.id]: "" }));
                  }}
                >
                  Gửi phản hồi
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

export function SellerMessagesPage() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [conversations, setConversations] = useState<ConversationRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [workingId, setWorkingId] = useState<string | null>(null);
  const [message, setMessage] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const activeShop = shops[0];
  const [offset, setOffset] = useState(0);
  const sendLock = useRef(false);

  useEffect(() => {
    if (!activeShop) return;
    let cancelled = false;
    let timer: number;
    setConversations([]);
    const poll = async () => {
      try {
        const items = await sellerService.getSellerConversations(
          activeShop.id,
          offset,
        );
        if (!cancelled)
          setConversations((current) =>
            items.map((item) => ({
              ...item,
              messages: mergeMessages(
                current.find((previous) => previous.id === item.id)?.messages ??
                  [],
                item.messages,
              ),
            })),
          );
      } catch (cause) {
        if (!cancelled)
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Không thể làm mới hộp thư.",
          );
      } finally {
        if (!cancelled) {
          setLoading(false);
          timer = window.setTimeout(() => void poll(), 3000);
        }
      }
    };
    void poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [activeShop?.id, offset]);
  useEffect(() => {
    let cancelled = false;
    sellerService
      .getMyShops()
      .then(async (data) => {
        if (cancelled) return;
        setShops(data);
        // The page/poll effect owns the single in-flight conversation request.
      })
      .catch((cause: unknown) => {
        if (!cancelled)
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải hộp thư.",
          );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const send = async (conversationId: string) => {
    const text = message[conversationId]?.trim();
    if (!text || !activeShop || sendLock.current) return;
    sendLock.current = true;
    const draft = message[conversationId];
    setWorkingId(conversationId);
    setError("");
    try {
      const saved = await sellerService.sendConversationMessage(
        conversationId,
        text,
      );
      setMessage((current) =>
        current[conversationId] === draft
          ? { ...current, [conversationId]: "" }
          : current,
      );
      setConversations((current) =>
        current.map((item) =>
          item.id === conversationId
            ? { ...item, messages: mergeMessages(item.messages, [saved]) }
            : item,
        ),
      );
    } catch (cause) {
      setError(
        cause instanceof ApiError ? cause.message : "Không thể gửi tin nhắn.",
      );
    } finally {
      sendLock.current = false;
      setWorkingId(null);
    }
  };

  return (
    <>
      <PageHeading
        title="Hộp thư khách hàng"
        description="Tư vấn và giải đáp thắc mắc cho người mua hàng."
      />
      {error && (
        <p role="alert" className="checkout-error">
          {error}
        </p>
      )}
      {activeShop && (
        <div className="actions">
          <button
            disabled={offset === 0}
            onClick={() => {
              setLoading(true);
              setOffset((value) => Math.max(0, value - 20));
            }}
          >
            Trang trước
          </button>
          <span>Trang {offset / 20 + 1}</span>
          <button
            disabled={conversations.length < 20 || loading}
            onClick={() => {
              setLoading(true);
              setOffset((value) => value + 20);
            }}
          >
            Trang sau
          </button>
        </div>
      )}
      {loading ? (
        <div className="workspace-card">
          <p role="status">Đang tải hội thoại tin nhắn...</p>
        </div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để nhận tin nhắn.</p>
        </div>
      ) : conversations.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có cuộc trò chuyện nào từ khách hàng.</p>
        </div>
      ) : (
        conversations.map((conversation) => (
          <div className="workspace-card workspace-form" key={conversation.id}>
            <h3>
              {conversation.customer_name} · {conversation.customer_email}
            </h3>
            <MessageHistoryButton
              conversationId={conversation.id}
              oldestId={conversation.messages[0]?.id}
              onError={setError}
              onMessages={(messages) =>
                setConversations((current) =>
                  current.map((item) =>
                    item.id === conversation.id
                      ? {
                          ...item,
                          messages: mergeMessages(item.messages, messages),
                        }
                      : item,
                  ),
                )
              }
            />
            <div className="message-thread">
              {conversation.messages.map((item) => (
                <div
                  className={`chat-bubble ${item.sender_id !== conversation.customer_id ? "mine" : ""}`}
                  key={item.id}
                >
                  <small>
                    {item.sender_id !== conversation.customer_id
                      ? "Shop"
                      : conversation.customer_name}
                  </small>
                  <p>{item.body}</p>
                  <small>
                    {new Date(item.created_at).toLocaleString("vi-VN")}
                  </small>
                </div>
              ))}
            </div>
            <div className="actions">
              <input
                placeholder="Nhập câu trả lời..."
                value={message[conversation.id] || ""}
                onChange={(event) =>
                  setMessage((current) => ({
                    ...current,
                    [conversation.id]: event.target.value,
                  }))
                }
              />
              <button
                className="btn btn-dark"
                disabled={
                  !message[conversation.id]?.trim() || workingId !== null
                }
                onClick={() => void send(conversation.id)}
              >
                {workingId === conversation.id ? "Đang gửi…" : "Gửi"}
              </button>
            </div>
          </div>
        ))
      )}
    </>
  );
}
