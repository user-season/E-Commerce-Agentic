import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { ApiError, sellerService, type ShopRead } from "../../lib/api";
import type {
  ConversationRead,
  ShopOrderRead,
} from "../../lib/api/services/sellerService";
import { mergeMessages } from "../../features/marketplace/utils/messages";
import { InboxThreadList } from "../../features/marketplace/components/InboxThreadList";
import { MessageHistoryButton } from "../../features/marketplace/components/MessageHistoryButton";
import { SellerReviewsWorkspace } from "../../features/reviews/SellerReviewsWorkspace";
import { vnd } from "../../data/store";
import {
  PageHeading,
  Pill,
} from "../../features/marketplace/components/WorkspaceLayout";
import { toast } from "../../lib/toast";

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
        const message = cause instanceof ApiError ? cause.message : "Không thể tải gian hàng.";
        setError(message);
        toast.error(message, { id: "seller-orders-shops-error" });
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
        const message = cause instanceof ApiError ? cause.message : "Không thể tải đơn hàng gian hàng.";
        setError(message);
        toast.error(message, { id: "seller-orders-load-error" });
        setOrders([]);
      }
    }).finally(() => {
      if (!cancelled) setLoading(false);
    });
    return () => { cancelled = true; };
  }, [activeShop?.id, page, refreshKey]);

  const updateOrder = async (partId: string, action: "advance" | "cancel") => {
    setWorkingId(partId);
    try {
      if (action === "cancel") await sellerService.cancelShopOrder(partId);
      else await sellerService.advanceShopOrder(partId);
      toast.success(
        action === "cancel"
          ? "Đã hủy đơn hàng thành công."
          : "Đã cập nhật trạng thái đơn hàng thành công.",
      );
      refetchOrders();
    } catch (cause) {
      toast.error(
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

export function SellerReviewsPage() {
  return <SellerReviewsWorkspace />;
}

export function SellerMessagesPage() {
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [conversations, setConversations] = useState<ConversationRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [workingId, setWorkingId] = useState<string | null>(null);
  const [message, setMessage] = useState<Record<string, string>>({});
  const activeShop = shops[0];
  const [offset, setOffset] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const sendLock = useRef(false);
  const activeConversation =
    conversations.find((item) => item.id === selectedId) ?? conversations[0] ?? null;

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
        if (!cancelled) {
          toast.error(
            cause instanceof ApiError
              ? cause.message
              : "Không thể làm mới hộp thư.",
            { id: "seller-messages-poll-error" },
          );
        }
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
        if (!cancelled) {
          toast.error(
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải hộp thư.",
            { id: "seller-messages-shops-error" },
          );
        }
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
      toast.error(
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
        <div className="inbox-shell">
          <InboxThreadList
            conversations={conversations}
            activeId={activeConversation?.id ?? null}
            mode="seller"
            onSelect={(item) => setSelectedId(item.id)}
          />
          {activeConversation && (
            <div className="workspace-card workspace-form" key={activeConversation.id}>
              <div className="inbox-detail-header">
                <h3>{activeConversation.customer_name}</h3>
                {activeConversation.customer_email && (
                  <small>{activeConversation.customer_email}</small>
                )}
              </div>
              <MessageHistoryButton
                conversationId={activeConversation.id}
                oldestId={activeConversation.messages[0]?.id}
                onError={(errMsg) => toast.error(errMsg)}
                onMessages={(messages) =>
                  setConversations((current) =>
                    current.map((item) =>
                      item.id === activeConversation.id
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
                {activeConversation.messages.map((item) => (
                  <div
                    className={`chat-bubble ${item.sender_id !== activeConversation.customer_id ? "mine" : ""}`}
                    key={item.id}
                  >
                    <small>
                      {item.sender_id !== activeConversation.customer_id
                        ? "Shop"
                        : activeConversation.customer_name}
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
                  value={message[activeConversation.id] || ""}
                  onChange={(event) =>
                    setMessage((current) => ({
                      ...current,
                      [activeConversation.id]: event.target.value,
                    }))
                  }
                />
                <button
                  className="btn btn-dark"
                  disabled={
                    !message[activeConversation.id]?.trim() || workingId !== null
                  }
                  onClick={() => void send(activeConversation.id)}
                >
                  {workingId === activeConversation.id ? "Đang gửi…" : "Gửi"}
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}
