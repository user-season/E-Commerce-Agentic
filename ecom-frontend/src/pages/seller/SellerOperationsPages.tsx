import { useEffect, useState } from "react";
import { Link } from "react-router";
import { useMarketplace } from "../../app/providers/MarketplaceProvider";
import { useShop } from "../../app/providers/ShopProvider";
import { sellerService, type ShopRead } from "../../lib/api";
import { vnd } from "../../data/store";
import { Field, PageHeading, Pill, uid } from "../../features/marketplace/components/WorkspaceLayout";
import { useOrderTransition } from "../../features/marketplace/hooks/useOrderTransition";

export function SellerOrdersPage() {
  const m = useMarketplace();
  const shop = useShop();
  const transition = useOrderTransition();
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
  const orders = activeShop
    ? shop.getDemoOrders().filter((o) => o.lines.some((l) => l.product.sellerId === activeShop.id))
    : [];

  return (
    <>
      <PageHeading
        title="Đơn hàng gian hàng"
        description="Xử lý xác nhận, đóng gói và giao hàng cho người mua."
      />

      {loading ? (
        <div className="workspace-card"><p>Đang tải danh sách đơn hàng...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để quản lý đơn hàng.</p>
          <Link to="/seller/register" className="btn btn-dark" style={{ marginTop: 12, display: "inline-block" }}>
            Đăng ký mở gian hàng →
          </Link>
        </div>
      ) : orders.length === 0 ? (
        <div className="workspace-card">
          <p>Hiện chưa có đơn đặt hàng nào cho gian hàng của bạn.</p>
        </div>
      ) : (
        <div className="workspace-stack">
          {orders.map((o) => (
            <div className="workspace-card" key={o.id}>
              <div className="workspace-row">
                <strong>{o.id}</strong>
                <Pill status={m.orderStatuses[o.id] || "Chờ xác nhận"} />
              </div>
              <p>
                {o.lines
                  .filter((l) => l.product.sellerId === activeShop.id)
                  .map((l) => `${l.product.name} x${l.quantity}`)
                  .join(", ")}
              </p>
              <b>{vnd(o.total)}</b>
              <div className="actions">
                {[
                  ["Chờ xác nhận", "Đang đóng gói"],
                  ["Đang đóng gói", "Đang giao"],
                  ["Đang giao", "Đã giao"],
                ]
                  .filter(([from]) => (m.orderStatuses[o.id] || "Chờ xác nhận") === from)
                  .map(([from, to]) => (
                    <button
                      key={from}
                      className="btn btn-dark"
                      onClick={() => transition(o, to, "Seller")}
                    >
                      Chuyển: {to}
                    </button>
                  ))}
                {(m.orderStatuses[o.id] || "Chờ xác nhận") === "Chờ xác nhận" && (
                  <button onClick={() => transition(o, "Đã hủy", "Seller")}>
                    Từ chối / hủy
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

export function SellerReturnsPage() {
  const m = useMarketplace();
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
  const returns = activeShop
    ? m.returns.filter((r) =>
        m.products.some((p) => p.id === r.productId && p.sellerId === activeShop.id),
      )
    : [];

  return (
    <>
      <PageHeading
        title="Yêu cầu đổi trả"
        description="Xem bằng chứng khiếu nại, chấp nhận hoặc từ chối theo quy định."
      />

      {loading ? (
        <div className="workspace-card"><p>Đang tải yêu cầu đổi trả...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để quản lý đổi trả.</p>
        </div>
      ) : returns.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có yêu cầu đổi trả nào từ khách hàng.</p>
        </div>
      ) : (
        returns.map((r) => (
          <div className="workspace-card" key={r.id}>
            <div className="workspace-row">
              <strong>{r.orderId} · {r.reason}</strong>
              <Pill status={r.status} />
            </div>
            <p>{r.details} {r.evidence && `· ${r.evidence}`}</p>
            <div className="actions">
              {r.status === "requested" && (
                <>
                  <button
                    className="btn btn-dark"
                    onClick={() =>
                      m.setReturns((x) =>
                        x.map((y) => (y.id === r.id ? { ...y, status: "accepted" } : y)),
                      )
                    }
                  >
                    Chấp nhận
                  </button>
                  <button
                    onClick={() =>
                      m.setReturns((x) =>
                        x.map((y) => (y.id === r.id ? { ...y, status: "rejected" } : y)),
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
                      x.map((y) => (y.id === r.id ? { ...y, status: "refunded" } : y)),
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
        <div className="workspace-card"><p>Đang tải thông tin mã giảm giá...</p></div>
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
                      <td><b>{v.code}</b></td>
                      <td>{vnd(v.discount)}</td>
                      <td>{vnd(v.minSpend)}</td>
                      <td><Pill status={v.active ? "active" : "suspended"} /></td>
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
  const [replies, setReplies] = useState<Record<string, string>>({});

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  const activeShop = shops[0];
  const ownReviews = activeShop
    ? m.reviews.filter((r) =>
        m.products.some((p) => p.id === r.productId && p.sellerId === activeShop.id),
      )
    : [];

  return (
    <>
      <PageHeading
        title="Đánh giá của khách hàng"
        description="Xem phản hồi và phản hồi đánh giá từ người mua."
      />

      {loading ? (
        <div className="workspace-card"><p>Đang tải đánh giá...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào.</p>
        </div>
      ) : ownReviews.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có đánh giá nào cho sản phẩm thuộc gian hàng của bạn.</p>
        </div>
      ) : (
        <div className="workspace-stack">
          {ownReviews.map((r) => (
            <div className="workspace-card" key={r.id}>
              <div className="workspace-row">
                <b>{m.products.find((p) => p.id === r.productId)?.name || "Sản phẩm"}</b>
                <Pill status={r.status} />
              </div>
              <p>★ {r.rating}/5 · {r.author}</p>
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
                      x.map((y) => (y.id === r.id ? { ...y, reply: replies[r.id] ?? "" } : y)),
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
  const m = useMarketplace();
  const [shops, setShops] = useState<ShopRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<Record<string, string>>({});

  useEffect(() => {
    sellerService
      .getMyShops()
      .then((data) => setShops(data))
      .catch(() => setShops([]))
      .finally(() => setLoading(false));
  }, []);

  const activeShop = shops[0];
  const messages = activeShop
    ? m.messages.filter((x) => x.shopId === activeShop.id)
    : [];
  const contacts = [...new Set(messages.map((x) => x.customerEmail))];

  return (
    <>
      <PageHeading
        title="Hộp thư khách hàng"
        description="Tư vấn và giải đáp thắc mắc cho người mua hàng."
      />

      {loading ? (
        <div className="workspace-card"><p>Đang tải hội thoại tin nhắn...</p></div>
      ) : shops.length === 0 ? (
        <div className="workspace-card">
          <p>Bạn chưa có gian hàng nào để nhận tin nhắn.</p>
        </div>
      ) : contacts.length === 0 ? (
        <div className="workspace-card">
          <p>Chưa có cuộc trò chuyện nào từ khách hàng.</p>
        </div>
      ) : (
        contacts.map((email) => (
          <div className="workspace-card workspace-form" key={email}>
            <h3>{email}</h3>
            <div className="message-thread">
              {messages
                .filter((x) => x.customerEmail === email)
                .map((x) => (
                  <div
                    className={`chat-bubble ${x.sender === "seller" ? "mine" : ""}`}
                    key={x.id}
                  >
                    <small>{x.sender === "seller" ? "Shop" : "Khách"}</small>
                    <p>{x.text}</p>
                  </div>
                ))}
            </div>
            <div className="actions">
              <input
                placeholder="Nhập câu trả lời..."
                value={message[email] || ""}
                onChange={(e) => setMessage((v) => ({ ...v, [email]: e.target.value }))}
              />
              <button
                className="btn btn-dark"
                disabled={!message[email]?.trim() || !activeShop}
                onClick={() => {
                  if (!activeShop) return;
                  m.setMessages((v) => [
                    ...v,
                    {
                      id: uid(),
                      shopId: activeShop.id,
                      sender: "seller",
                      text: message[email].trim(),
                      createdAt: new Date().toISOString(),
                      customerEmail: email,
                    },
                  ]);
                  setMessage((s) => ({ ...s, [email]: "" }));
                }}
              >
                Trả lời
              </button>
            </div>
          </div>
        ))
      )}
    </>
  );
}
