import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { Bot, ChevronDown, Send, X } from "lucide-react";
import { useAuth } from "../../app/providers/AuthProvider";
import { ApiError } from "../../lib/api/errors";
import {
  sendMessage,
  type ChatProduct,
  type ChatShop,
} from "../../lib/api/services/chatService";

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  products?: ChatProduct[];
  shops?: ChatShop[];
  appliedFilters?: Record<string, unknown>;
  clarification?: string | null;
  comparison?: Array<Record<string, unknown>>;
};

const MAX_MESSAGE_LENGTH = 4000;
const filterLabels: Record<string, string> = {
  search: "Từ khóa",
  category_id: "Danh mục",
  min_price: "Giá từ",
  max_price: "Giá tối đa",
  min_rating: "Đánh giá tối thiểu",
  min_sold: "Lượt bán tối thiểu",
  brand: "Thương hiệu",
  sort: "Sắp xếp",
  page: "Trang",
  page_size: "Số sản phẩm mỗi trang",
  name: "Sản phẩm",
  price: "Giá",
  average_rating: "Đánh giá trung bình",
  review_count: "Số lượt đánh giá",
  sold_count: "Đã bán",
  selected_variant: "Phiên bản",
  attributes: "Thuộc tính",
  in_stock: "Tình trạng hàng",
  available_quantity: "Số lượng còn lại",
  sku: "Mã SKU",
};

function displayValue(key: string, value: unknown): string {
  if (value == null) return "—";
  if (typeof value === "boolean") {
    return key === "in_stock" ? (value ? "Còn hàng" : "Hết hàng") : value ? "Có" : "Không";
  }
  if (/price/i.test(key) && (typeof value === "number" || typeof value === "string")) {
    const price = Number(value);
    if (value !== "" && Number.isFinite(price)) {
      return `${price.toLocaleString("vi-VN", { maximumFractionDigits: 0 })}₫`;
    }
  }
  if (value && typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function displayLabel(key: string): string {
  return filterLabels[key] ?? key.replaceAll("_", " ");
}

function productHeading(product: Record<string, unknown>, index: number): string {
  return typeof product.name === "string" ? product.name : `Sản phẩm ${index + 1}`;
}

export function ChatWidget() {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestVersion = useRef(0);
  const nextMessageId = useRef(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);

  const closePanel = useCallback(() => {
    setIsOpen(false);
    launcherRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") closePanel();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [closePanel, isOpen]);

  useEffect(() => {
    if (isOpen && auth.isAuthenticated) inputRef.current?.focus();
  }, [isOpen, auth.isAuthenticated]);

  useEffect(() => {
    requestVersion.current += 1;
    return () => {
      requestVersion.current += 1;
    };
  }, []);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const message = input.trim();
    if (!auth.isAuthenticated || isSending || !message || message.length > MAX_MESSAGE_LENGTH) return;

    const version = requestVersion.current;
    const previousConversationId = conversationId;
    setInput("");
    setError(null);
    const messageId = ++nextMessageId.current;
    setMessages((current) => [
      ...current,
      { id: messageId, role: "user", content: message },
    ]);
    setIsSending(true);

    try {
      const response = await sendMessage(message, previousConversationId);
      if (version !== requestVersion.current) return;
      setConversationId(response.conversation_id);
      setMessages((current) => [
        ...current,
        {
          id: ++nextMessageId.current,
          role: "assistant",
          content: response.answer,
          products: response.products,
          shops: response.shops,
          appliedFilters: response.applied_filters,
          clarification: response.clarification,
          comparison: response.comparison,
        },
      ]);
    } catch (cause) {
      if (version !== requestVersion.current) return;
      setInput(message);
      setError(
        cause instanceof ApiError && cause.status === 401
          ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
          : "Không thể gửi tin nhắn lúc này. Vui lòng thử lại.",
      );
      setMessages((current) => current.filter((item) => item.id !== messageId));
    } finally {
      if (version === requestVersion.current) setIsSending(false);
    }
  };

  return (
    <div className="chat-widget">
      {isOpen && (
        <section id="chat-panel" className="chat-panel" aria-label="Trợ lý mua sắm">
          <header className="chat-header">
            <span className="chat-avatar" aria-hidden="true"><Bot size={20} /></span>
            <div className="chat-heading">
              <strong>Trợ lý mua sắm</strong>
              <span>Hỗ trợ tìm sản phẩm phù hợp</span>
            </div>
            <button
              className="chat-icon-button"
              type="button"
              aria-label="Thu nhỏ trò chuyện"
              onClick={closePanel}
            >
              <ChevronDown size={20} />
            </button>
          </header>

          <div className="chat-messages" role="log" aria-live="polite" aria-relevant="additions">
            {!auth.isAuthenticated ? (
              <div className="chat-welcome">
                <p>Đăng nhập để trò chuyện với trợ lý mua sắm.</p>
                <button
                  className="chat-login-button"
                  type="button"
                  onClick={() => navigate("/auth/login", {
                    state: { from: location.pathname + location.search },
                  })}
                >
                  Đăng nhập
                </button>
              </div>
            ) : (
              <>
                {messages.length === 0 && (
                  <p className="chat-welcome">Xin chào! Bạn đang tìm sản phẩm nào?</p>
                )}
                {messages.map((message) => (
                  <article className={`chat-message chat-message-${message.role}`} key={message.id}>
                    <p>{message.content}</p>
                    {message.clarification && (
                      <p className="chat-clarification" role="note">
                        <strong>Cần làm rõ:</strong> {message.clarification}
                      </p>
                    )}
                    {message.comparison && message.comparison.length > 0 && (
                      <section className="chat-comparison" aria-label="So sánh sản phẩm">
                        <h4 className="sr-only">So sánh sản phẩm</h4>
                        {message.comparison.map((product, index) => (
                          <article className="chat-comparison-item" key={
                            typeof product.id === "string" ? product.id : `${productHeading(product, index)}-${index}`
                          }>
                            <h5>{productHeading(product, index)}</h5>
                            <dl>
                              {Object.entries(product)
                                .filter(([key]) => key !== "id" && key !== "slug" && key !== "thumbnail_url")
                                .map(([key, value]) => (
                                  <div key={key}>
                                    <dt>{displayLabel(key)}</dt>
                                    <dd>{displayValue(key, value)}</dd>
                                  </div>
                                ))}
                            </dl>
                          </article>
                        ))}
                      </section>
                    )}
                    {message.products && message.products.length > 0 && (
                      <div className="chat-products" aria-label="Sản phẩm được gợi ý">
                        {message.products.map((product) => (
                          <Link
                            className="chat-product"
                            to={`/products/${product.id}`}
                            key={product.id}
                          >
                            {product.thumbnail_url && (
                              <img src={product.thumbnail_url} alt="" loading="lazy" />
                            )}
                            <span>
                              <strong>{product.name}</strong>
                              <small>{displayValue("min_price", product.min_price)}</small>
                            </span>
                          </Link>
                        ))}
                      </div>
                    )}
                    {message.shops && message.shops.length > 0 && (
                      <div className="chat-products" aria-label="Cửa hàng được gợi ý">
                        {message.shops.map((shop) => (
                          <Link className="chat-product" to={`/shops/${shop.id}`} key={shop.id}>
                            <span><strong>{shop.name}</strong></span>
                          </Link>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
                {isSending && <p className="chat-status" role="status">Trợ lý đang trả lời…</p>}
                {error && <p className="chat-error" role="alert">{error}</p>}
              </>
            )}
          </div>

          {auth.isAuthenticated && (
            <form className="chat-composer" onSubmit={handleSubmit}>
              <label className="sr-only" htmlFor="chat-message-input">Tin nhắn</label>
              <textarea
                id="chat-message-input"
                ref={inputRef}
                value={input}
                maxLength={MAX_MESSAGE_LENGTH}
                placeholder="Nhập tin nhắn…"
                rows={1}
                disabled={isSending}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
              />
              <button
                type="submit"
                className="chat-send-button"
                aria-label="Gửi tin nhắn"
                disabled={isSending || !input.trim()}
              >
                <Send size={17} />
              </button>
            </form>
          )}
        </section>
      )}

      <button
        className="chat-launcher"
        type="button"
        aria-label={isOpen ? "Đóng trợ lý mua sắm" : "Mở trợ lý mua sắm"}
        aria-expanded={isOpen}
        aria-controls={isOpen ? "chat-panel" : undefined}
        ref={launcherRef}
        onClick={() => setIsOpen((open) => !open)}
      >
        {isOpen ? <X size={23} /> : <Bot size={23} />}
      </button>
    </div>
  );
}
