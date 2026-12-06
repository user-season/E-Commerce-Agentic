import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useShop } from "../../app/providers/ShopProvider";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { useAuth } from "../../app/providers/AuthProvider";
import { type Product } from "../../data/store";
import { ProductCard } from "../../components/product/ProductCard";
import {
  PageHeading,
  Empty,
  Field,
} from "../../features/marketplace/components/WorkspaceLayout";
import { ApiError, sellerService } from "../../lib/api";
import type { ConversationRead, ShopRead } from "../../lib/api/services/sellerService";
import { getShop } from "../../lib/api/services/shopService";
import { mergeMessages } from "../../features/marketplace/utils/messages";
import { InboxThreadList } from "../../features/marketplace/components/InboxThreadList";
import { MessageHistoryButton } from "../../features/marketplace/components/MessageHistoryButton";
import { CustomerNotificationsWorkspace } from "../../features/notifications/CustomerNotificationsWorkspace";
import { toast } from "../../lib/toast";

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
      if (active) {
        const message = "Không thể tải sản phẩm yêu thích. Vui lòng thử lại.";
        setError(message);
        toast.error(message, { id: "wishlist-load-error" });
      }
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
  const s = useShop();
  const [resolvedShops, setResolvedShops] = useState<Record<string, ShopRead>>({});
  const [loadingMissing, setLoadingMissing] = useState(false);

  const missingIds = s.followedShops.filter(
    (id) => !m.shops.some((shop) => shop.id === id) && !resolvedShops[id],
  );
  const missingKey = JSON.stringify(missingIds);

  useEffect(() => {
    if (!missingIds.length) return;
    let active = true;
    setLoadingMissing(true);
    Promise.allSettled(missingIds.map((id) => getShop(id)))
      .then((results) => {
        if (!active) return;
        const found: Record<string, ShopRead> = {};
        results.forEach((res) => {
          if (res.status === "fulfilled" && res.value) {
            found[res.value.id] = res.value;
          }
        });
        if (Object.keys(found).length > 0) {
          setResolvedShops((prev) => ({ ...prev, ...found }));
        }
      })
      .finally(() => {
        if (active) setLoadingMissing(false);
      });
    return () => {
      active = false;
    };
  }, [missingKey]);

  const items = s.followedShops.map((id) => {
    const cached = m.shops.find((shop) => shop.id === id);
    const fetched = resolvedShops[id];
    return {
      id,
      name: fetched?.name ?? cached?.name ?? `Gian hàng #${id.slice(0, 8)}`,
    };
  });

  return (
    <>
      <PageHeading
        title="Cửa hàng đang theo dõi"
        description="Các gian hàng bạn đang quan tâm và theo dõi (lưu đồng bộ trên máy chủ)."
      />
      {s.followedShopsLoading || loadingMissing ? (
        <p role="status">Đang tải danh sách cửa hàng theo dõi...</p>
      ) : !items.length ? (
        <Empty
          title="Bạn chưa theo dõi cửa hàng nào"
          detail="Khám phá các gian hàng và nhấn Theo dõi để cập nhật nhanh sản phẩm mới."
        />
      ) : (
        <div className="workspace-stack">
          {items.map((shop) => (
            <div className="workspace-card workspace-row" key={shop.id}>
              <Link to={`/shops/${shop.id}`}>
                <b>{shop.name}</b>
              </Link>
              <button
                type="button"
                onClick={() => void s.toggleFollowShop(shop.id, shop.name)}
              >
                Bỏ theo dõi
              </button>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

export function NotificationsPage() {
  return <CustomerNotificationsWorkspace />;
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

  const selectionVersion = useRef(0);
  const sendLock = useRef(false);
  useEffect(() => {
    if (!a.isAuthenticated) return;
    let cancelled = false;
    const version = ++selectionVersion.current;
    setLoading(true);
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
        if (!cancelled && version === selectionVersion.current) {
          toast.error(
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải tin nhắn.",
          );
        }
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
  };
  const send = async () => {
    if (!selectedConversation || !message.trim() || sendLock.current) return;
    sendLock.current = true;
    const text = message;
    setSending(true);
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
      setConversations((current) =>
        current.map((item) =>
          item.id === saved.conversation_id
            ? { ...item, messages: mergeMessages(item.messages, [saved]) }
            : item,
        ),
      );
      // POST already returned the durable message; polling synchronizes later.
    } catch (cause) {
      toast.error(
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
      {loading ? (
        <p role="status">Đang tải hội thoại…</p>
      ) : conversations.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có cuộc trò chuyện nào.</p>
          <Link to="/shops">Khám phá cửa hàng để bắt đầu nhắn tin</Link>
        </div>
      ) : (
        <div className="inbox-shell">
          <InboxThreadList
            conversations={conversations}
            activeId={selectedConversation?.id ?? null}
            currentUserId={a.user?.id}
            mode="customer"
            onSelect={(item) => selectShop(item.shop_id)}
          />
          <div className="workspace-card workspace-form">
            {selectedConversation && (
              <div className="inbox-detail-header">
                <h3>{selectedConversation.shop_name}</h3>
              </div>
            )}
            {selectedConversation && (
              <MessageHistoryButton
                key={selectedConversation.id}
                conversationId={selectedConversation.id}
                oldestId={selectedConversation.messages[0]?.id}
                onError={(errMsg) => toast.error(errMsg)}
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
        </div>
      )}
    </>
  );
}
