import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useShop } from "../../app/providers/ShopProvider";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { useAuth } from "../../app/providers/AuthProvider";
import { vnd, type Product } from "../../data/store";
import { ProductCard } from "../../components/product/ProductCard";
import {
  PageHeading,
  Empty,
  Field,
} from "../../features/marketplace/components/WorkspaceLayout";
import { ApiError, sellerService } from "../../lib/api";
import type { ConversationRead } from "../../lib/api/services/sellerService";
import { mergeMessages } from "../../features/marketplace/utils/messages";
import { MessageHistoryButton } from "../../features/marketplace/components/MessageHistoryButton";

export function WishlistPage() {
  const m = useMarketplace();
  const s = useShop();
  const [loadedProducts, setLoadedProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const savedIds = s.wishlist.map(String);
  const missingIds = savedIds.filter((id) => !m.publicProducts.some((product) => String(product.id) === id && !product.summaryOnly));

  useEffect(() => {
    let active = true;
    if (!missingIds.length) {
      setLoadedProducts([]);
      setLoading(false);
      setError(null);
      return () => { active = false; };
    }
    setLoading(true);
    setError(null);
    m.ensureProducts(missingIds).then((products) => {
      if (active) setLoadedProducts(products);
    }).catch(() => {
      if (active) setError("Không thể tải sản phẩm yêu thích. Vui lòng thử lại.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [m.ensureProducts, JSON.stringify(missingIds), retry]);

  const allProducts = [...m.publicProducts, ...loadedProducts];
  const loved = savedIds.flatMap((id) => {
    const product = allProducts.find((item) => String(item.id) === id && !item.summaryOnly);
    return product ? [product] : [];
  });

  return (
    <>
      <PageHeading
        title="Sản phẩm yêu thích"
        description="Danh sách sản phẩm bạn đã lưu để xem lại sau."
      />
      {loading ? (
        <p role="status">Đang tải sản phẩm yêu thích...</p>
      ) : error ? (
        <div role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => setRetry((value) => value + 1)}>Thử lại</button>
        </div>
      ) : loved.length ? (
        <div className="product-grid workspace-product-grid">
          {loved.map((p) => (
            <ProductCard product={p} key={p.id} />
          ))}
        </div>
      ) : (
        <Empty
          title="Bạn chưa có sản phẩm yêu thích nào"
          detail="Hãy khám phá các sản phẩm và nhấn biểu tượng trái tim để lưu lại."
        />
      )}
    </>
  );
}

export function FollowingPage() {
  const m = useMarketplace();

  return (
    <>
      <PageHeading
        title="Cửa hàng đang theo dõi"
        description="Các gian hàng bạn đang quan tâm và theo dõi."
      />
      {!m.followedShops.length ? (
        <Empty title="Bạn chưa theo dõi cửa hàng nào" />
      ) : (
        m.shops
          .filter((x) => m.followedShops.includes(x.id))
          .map((shop) => (
            <div className="workspace-card workspace-row" key={shop.id}>
              <Link to={`/shops/${shop.id}`}>
                <b>{shop.name}</b>
              </Link>
              <button
                type="button"
                onClick={() =>
                  m.setFollowedShops((v) => v.filter((id) => id !== shop.id))
                }
              >
                Bỏ theo dõi
              </button>
            </div>
          ))
      )}
    </>
  );
}

export function SearchHistoryPage() {
  const m = useMarketplace();

  return (
    <>
      <PageHeading
        title="Lịch sử tìm kiếm"
        action={
          m.searchHistory.length > 0 ? (
            <button
              type="button"
              className="mini-link"
              onClick={() => m.setSearchHistory([])}
            >
              Xóa toàn bộ lịch sử
            </button>
          ) : undefined
        }
      />
      <div className="workspace-card">
        {m.searchHistory.length ? (
          m.searchHistory.map((q) => (
            <div key={q} className="workspace-row">
              <Link to={`/products?q=${encodeURIComponent(q)}`}>{q} ↗</Link>
              <button
                type="button"
                onClick={() =>
                  m.setSearchHistory((a) => a.filter((x) => x !== q))
                }
              >
                Xóa
              </button>
            </div>
          ))
        ) : (
          <p>Không có lịch sử tìm kiếm nào.</p>
        )}
      </div>
    </>
  );
}

export function VoucherPage() {
  const m = useMarketplace();
  const [query, setQuery] = useState("");
  const filtered = m.vouchers.filter(
    (v) =>
      v.active &&
      (!query || v.code.toLowerCase().includes(query.toLowerCase())),
  );

  return (
    <>
      <PageHeading
        title="Ví ưu đãi"
        description="Các mã giảm giá khả dụng dành cho bạn."
      />
      <div className="workspace-card workspace-form">
        <Field label="Tìm mã voucher">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Nhập mã voucher..."
          />
        </Field>
      </div>
      {filtered.length === 0 ? (
        <div className="workspace-card">
          <p>Hiện tại chưa có mã ưu đãi nào khả dụng.</p>
        </div>
      ) : (
        <div className="address-grid">
          {filtered.map((v) => (
            <div className="workspace-card" key={v.id}>
              <small className="eyebrow">
                {v.shopId ? "ƯU ĐÃI GIAN HÀNG" : "VOUCHER TOÀN SÀN"}
              </small>
              <h3>{v.code}</h3>
              <p>
                Giảm {vnd(v.discount)} cho đơn từ {vnd(v.minSpend)}
              </p>
              <p>Đến ngày {v.expires}</p>
              <button
                type="button"
                className="btn btn-dark"
                onClick={() =>
                  m.setSavedVouchers((s) =>
                    s.includes(v.code)
                      ? s.filter((x) => x !== v.code)
                      : [...s, v.code],
                  )
                }
              >
                {m.savedVouchers.includes(v.code) ? "Bỏ lưu" : "Lưu voucher"}
              </button>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

export function LoyaltyPage() {
  const s = useShop();
  const a = useAuth();
  const orders = s
    .getDemoOrders()
    .filter((o) => !o.customerEmail || o.customerEmail === a.user?.email);
  const points = orders.reduce((n, o) => n + Math.floor(o.total / 100000), 0);

  return (
    <>
      <PageHeading
        title="Điểm thưởng NAOH"
        description="Điểm tích lũy từ các đơn hàng thành công của bạn."
      />
      <div className="workspace-card">
        <span className="eyebrow">SỐ DƯ TÍCH LŨY</span>
        <h2 style={{ fontSize: 42, margin: "8px 0" }}>{points} điểm</h2>
        <p>Mỗi 100.000₫ giá trị đơn hàng tích lũy 1 điểm thưởng.</p>
        <p>Đơn hàng ghi nhận: {orders.length}</p>
      </div>
    </>
  );
}

export function NotificationsPage() {
  const m = useMarketplace();

  return (
    <>
      <PageHeading
        title="Thông báo"
        action={
          m.notifications.length > 0 ? (
            <button
              type="button"
              className="mini-link"
              onClick={() =>
                m.setNotifications((s) => s.map((n) => ({ ...n, read: true })))
              }
            >
              Đánh dấu tất cả đã đọc
            </button>
          ) : undefined
        }
      />
      {m.notifications.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn không có thông báo mới nào.</p>
        </div>
      ) : (
        <div className="workspace-stack">
          {m.notifications.map((n) => (
            <div key={n.id} className="workspace-card workspace-row">
              <div>
                <strong>
                  {n.read ? "" : "● "}
                  {n.title}
                </strong>
                <p>{n.body}</p>
                <small>{n.createdAt}</small>
              </div>
              <button
                type="button"
                onClick={() =>
                  m.setNotifications((s) =>
                    s.map((x) => (x.id === n.id ? { ...x, read: !x.read } : x)),
                  )
                }
              >
                {n.read ? "Chưa đọc" : "Đã đọc"}
              </button>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

export function CustomerMessagesPage() {
  const a = useAuth();
  const [searchParams] = useSearchParams();
  const requestedShopId = searchParams.get("shopId");
  const [conversations, setConversations] = useState<ConversationRead[]>([]);
  const [shopId, setShopId] = useState("");
  const [conversation, setConversation] = useState<ConversationRead | null>(
    null,
  );
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const selectionVersion = useRef(0);
  const sendLock = useRef(false);
  useEffect(() => {
    if (!a.isAuthenticated) return;
    let cancelled = false;
    const version = ++selectionVersion.current;
    setLoading(true);
    setError("");
    setConversations([]);
    setConversation(null);
    setShopId("");
    setMessage("");
    const load = async () => {
      try {
        const history = await sellerService.getCustomerConversations();
        if (cancelled || version !== selectionVersion.current) return;
        const threads = history.filter((item) => item.messages.length > 0);
        // A new thread is opened only by an explicit link from a shop page.
        const selected = requestedShopId
          ? threads.find((item) => item.shop_id === requestedShopId) ??
            await sellerService.getOrCreateConversation(requestedShopId)
          : threads[0] ?? null;
        if (!cancelled && version === selectionVersion.current) {
          setConversations(
            selected && !threads.some((item) => item.id === selected.id)
              ? [selected, ...threads]
              : threads,
          );
          setConversation(selected);
          setShopId(selected?.shop_id ?? "");
        }
      } catch (cause) {
        if (!cancelled && version === selectionVersion.current)
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải tin nhắn.",
          );
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [a.isAuthenticated, a.user?.id, requestedShopId]);

  useEffect(() => {
    if (!conversation || !a.isAuthenticated) return;
    let cancelled = false;
    let timer: number;
    const id = conversation.id;
    const version = selectionVersion.current;
    const poll = async () => {
      try {
        const messages = await sellerService.getConversationMessages(id);
        if (!cancelled && version === selectionVersion.current)
          setConversation((current) =>
            current?.id === id
              ? {
                  ...current,
                  messages: mergeMessages(current.messages, messages),
                }
              : current,
          );
      } catch {
        /* Keep the last loaded thread; the next poll can recover. */
      } finally {
        if (!cancelled) timer = window.setTimeout(() => void poll(), 3000);
      }
    };
    timer = window.setTimeout(() => void poll(), 3000);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [conversation?.id, a.isAuthenticated, shopId]);

  const selectedConversation =
    conversation?.shop_id === shopId ? conversation : null;
  const selectShop = (nextShopId: string) => {
    const selected = conversations.find((item) => item.shop_id === nextShopId);
    if (!selected || nextShopId === shopId) return;
    ++selectionVersion.current;
    // Keep loaded history when switching between existing contacts.
    if (conversation) {
      setConversations((current) => current.map((item) =>
        item.id === conversation.id ? conversation : item,
      ));
    }
    setShopId(nextShopId);
    setConversation(selected);
    setMessage("");
    setError("");
  };
  const send = async () => {
    if (!selectedConversation || !message.trim() || sendLock.current) return;
    sendLock.current = true;
    const text = message;
    setSending(true);
    setError("");
    try {
      const saved = await sellerService.sendConversationMessage(
        selectedConversation.id,
        text.trim(),
      );
      setMessage((current) => (current === text ? "" : current));
      setConversation((current) =>
        current?.id === saved.conversation_id
          ? { ...current, messages: mergeMessages(current.messages, [saved]) }
          : current,
      );
      // POST already returned the durable message; polling synchronizes later.
    } catch (cause) {
      setError(
        cause instanceof ApiError ? cause.message : "Không thể gửi tin nhắn.",
      );
    } finally {
      sendLock.current = false;
      setSending(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Tin nhắn với người bán"
        description="Trao đổi thông tin trực tiếp với gian hàng."
      />
      {error && (
        <p role="alert" className="checkout-error">
          {error}
        </p>
      )}
      {loading ? (
        <p role="status">Đang tải hội thoại…</p>
      ) : conversations.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có cuộc trò chuyện nào.</p>
          <Link to="/shops">Khám phá cửa hàng để bắt đầu nhắn tin</Link>
        </div>
      ) : (
        <div className="workspace-card workspace-form">
          <Field label="Cuộc trò chuyện">
            <select
              value={shopId}
              onChange={(event) => void selectShop(event.target.value)}
            >
              {conversations.map((item) => (
                <option key={item.id} value={item.shop_id}>
                  {item.shop_name}
                </option>
              ))}
            </select>
          </Field>
          {selectedConversation && (
            <MessageHistoryButton
              key={selectedConversation.id}
              conversationId={selectedConversation.id}
              oldestId={selectedConversation.messages[0]?.id}
              onError={setError}
              onMessages={(messages) =>
                setConversation((current) =>
                  current?.id === selectedConversation.id
                    ? {
                        ...current,
                        messages: mergeMessages(current.messages, messages),
                      }
                    : current,
                )
              }
            />
          )}
          <div className="message-thread">
            {!selectedConversation?.messages.length ? (
              <p
                style={{
                  color: "#9ca3af",
                  textAlign: "center",
                  margin: "auto",
                }}
              >
                Chưa có tin nhắn nào với gian hàng này.
              </p>
            ) : (
              selectedConversation.messages.map((item) => (
                <div
                  key={item.id}
                  className={`chat-bubble ${item.sender_id === a.user?.id ? "mine" : ""}`}
                >
                  <small>
                    {item.sender_id === a.user?.id ? "Bạn" : item.sender_name}
                  </small>
                  <p>{item.body}</p>
                  <small>
                    {new Date(item.created_at).toLocaleString("vi-VN")}
                  </small>
                </div>
              ))
            )}
          </div>
          <Field label="Nội dung tin nhắn">
            <textarea
              rows={3}
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Nhập nội dung tin nhắn..."
            />
          </Field>
          <button
            className="btn btn-dark"
            type="button"
            disabled={!message.trim() || !selectedConversation || sending}
            onClick={() => void send()}
          >
            {sending ? "Đang gửi…" : "Gửi"}
          </button>
        </div>
      )}
    </>
  );
}
