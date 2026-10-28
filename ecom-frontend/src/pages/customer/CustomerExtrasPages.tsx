import { useState } from "react";
import { Link } from "react-router";
import { useShop } from "../../app/providers/ShopProvider";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { useAuth } from "../../app/providers/AuthProvider";
import { vnd } from "../../data/store";
import { ProductCard } from "../../components/product/ProductCard";
import { PageHeading, Empty, Field, uid } from "../../features/marketplace/components/WorkspaceLayout";

export function WishlistPage() {
  const m = useMarketplace();
  const s = useShop();
  const loved = m.publicProducts.filter((p) =>
    s.wishlist.some((id) => String(id) === String(p.id)),
  );

  return (
    <>
      <PageHeading
        title="Sản phẩm yêu thích"
        description="Danh sách sản phẩm bạn đã lưu để xem lại sau."
      />
      {loved.length ? (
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
                onClick={() => m.setSearchHistory((a) => a.filter((x) => x !== q))}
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
                <strong>{n.read ? "" : "● "}{n.title}</strong>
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
  const m = useMarketplace();
  const a = useAuth();
  const [shopId, setShopId] = useState(m.shops[0]?.id ?? "");
  const [message, setMessage] = useState("");
  const relevant = m.messages.filter(
    (x) => x.customerEmail === a.user?.email && x.shopId === shopId,
  );

  return (
    <>
      <PageHeading
        title="Tin nhắn với người bán"
        description="Trao đổi thông tin trực tiếp với gian hàng."
      />
      {m.shops.length === 0 ? (
        <div className="workspace-card">
          <p>Hiện chưa có gian hàng nào trong hệ thống để trò chuyện.</p>
        </div>
      ) : (
        <div className="workspace-card workspace-form">
          <Field label="Chọn gian hàng">
            <select value={shopId} onChange={(e) => setShopId(e.target.value)}>
              {m.shops.map((x) => (
                <option value={x.id} key={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </Field>
          <div className="message-thread">
            {relevant.length === 0 ? (
              <p style={{ color: "#9ca3af", textAlign: "center", margin: "auto" }}>
                Chưa có tin nhắn nào với gian hàng này.
              </p>
            ) : (
              relevant.map((x) => (
                <div
                  key={x.id}
                  className={`chat-bubble ${x.sender === "customer" ? "mine" : ""}`}
                >
                  <small>{x.sender === "customer" ? "Bạn" : "Người bán"}</small>
                  <p>{x.text}</p>
                </div>
              ))
            )}
          </div>
          <Field label="Nội dung tin nhắn">
            <textarea
              rows={3}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Nhập nội dung tin nhắn..."
            />
          </Field>
          <button
            className="btn btn-dark"
            type="button"
            disabled={!message.trim() || !shopId}
            onClick={() => {
              m.setMessages((s) => [
                ...s,
                {
                  id: uid(),
                  shopId,
                  sender: "customer",
                  text: message.trim(),
                  createdAt: new Date().toISOString(),
                  customerEmail: a.user?.email || "",
                },
              ]);
              setMessage("");
            }}
          >
            Gửi tin nhắn
          </button>
        </div>
      )}
    </>
  );
}
