import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Bot, ChevronDown, History, Maximize2, Minimize2, Plus, Send, Trash2, X } from "lucide-react";
import { useAuth } from "../../app/providers/AuthProvider";
import { ApiError } from "../../lib/api/errors";
import { toast } from "../../lib/toast";
import {
  deleteConversation,
  getConversation,
  listConversations,
  sendMessage,
  sendMessageStream,
  type ChatMode,
  type ChatProduct,
  type ChatShop,
  type ConversationSummary,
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
const CUSTOMER_QUICK_PROMPTS = [
  "Sản phẩm bán chạy nhất",
  "Kiểm tra giỏ hàng của tôi",
  "Đơn hàng gần nhất của tôi",
  "Chính sách đổi trả",
];
const SELLER_QUICK_PROMPTS = [
  "Tổng quan doanh thu & đơn hàng 30 ngày qua",
  "Kiểm tra sản phẩm sắp hết hàng",
  "Đơn hàng đang chờ xác nhận của shop",
  "Sản phẩm nào đang bị từ chối hoặc chờ duyệt?",
];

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

function AssistantMarkdown({ content }: { content: string }) {
  return (
    <Markdown
      remarkPlugins={[remarkGfm]}
      components={{
        a: ({ node, href, children, ...props }) =>
          href?.startsWith("/") && !href.startsWith("//") ? (
            <Link to={href} {...props}>{children}</Link>
          ) : (
            <a href={href} {...props}>{children}</a>
          ),
        table: ({ node, ...props }) => (
          <div
            className="chat-markdown-table-wrapper"
            role="region"
            aria-label="Bảng, có thể cuộn ngang"
            tabIndex={0}
          >
            <table {...props} />
          </div>
        ),
      }}
    >
      {content}
    </Markdown>
  );
}

export function ChatWidget() {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const chatMode: ChatMode = location.pathname.startsWith("/seller") ? "seller" : "customer";
  const isSellerMode = chatMode === "seller";
  const assistantTitle = isSellerMode ? "Trợ lý người bán" : "Trợ lý mua sắm";
  const assistantSubtitle = isSellerMode
    ? "Hỗ trợ đơn hàng, tồn kho, doanh thu & hộp thư"
    : "Hỗ trợ tìm sản phẩm, đơn hàng & chính sách";
  const welcomeMessage = isSellerMode
    ? "Xin chào! Tôi có thể hỗ trợ gì cho gian hàng của bạn?"
    : "Xin chào! Bạn đang tìm sản phẩm nào?";
  const quickPrompts = isSellerMode ? SELLER_QUICK_PROMPTS : CUSTOMER_QUICK_PROMPTS;
  // Keep first 3 useState slots stable (isOpen=0, input=1, messages=2).
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [isSending, setIsSending] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string>("Trợ lý đang trả lời…");
  const [showHistory, setShowHistory] = useState(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [streamingAnswer, setStreamingAnswer] = useState("");
  const [isExpanded, setIsExpanded] = useState(false);
  const requestVersion = useRef(0);
  const previousMode = useRef<ChatMode>(chatMode);
  const nextMessageId = useRef(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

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
    if (isOpen && auth.isAuthenticated && !showHistory) inputRef.current?.focus();
  }, [isOpen, auth.isAuthenticated, showHistory]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending, statusMessage, streamingAnswer]);

  useEffect(() => {
    requestVersion.current += 1;
    return () => {
      requestVersion.current += 1;
    };
  }, []);

  useEffect(() => {
    if (previousMode.current === chatMode) return;
    previousMode.current = chatMode;
    requestVersion.current += 1;
    setConversationId(undefined);
    setMessages([]);
    setConversations([]);
    setShowHistory(false);
    setIsSending(false);
    setStreamingAnswer("");
    setStatusMessage("Trợ lý đang trả lời…");
  }, [chatMode]);

  const refreshConversations = useCallback(async () => {
    if (!auth.isAuthenticated || typeof listConversations !== "function") return;
    setIsLoadingHistory(true);
    try {
      const items = await listConversations(20, chatMode);
      setConversations(items);
    } catch {
      // Keep chat usable even if history fetch fails transiently.
    } finally {
      setIsLoadingHistory(false);
    }
  }, [auth.isAuthenticated, chatMode]);

  const startNewConversation = useCallback(() => {
    requestVersion.current += 1;
    setConversationId(undefined);
    setMessages([]);
    setIsSending(false);
    setStreamingAnswer("");
    setShowHistory(false);
    inputRef.current?.focus();
  }, []);

  const openConversation = useCallback(async (id: string) => {
    if (typeof getConversation !== "function") return;
    setIsLoadingHistory(true);
    try {
      const detail = await getConversation(id, chatMode);
      setConversationId(detail.id);
      setMessages(
        detail.messages.map((item) => ({
          id: ++nextMessageId.current,
          role: item.role,
          content: item.content,
        })),
      );
      setShowHistory(false);
    } catch {
      toast.error("Không thể tải lịch sử cuộc trò chuyện.");
    } finally {
      setIsLoadingHistory(false);
    }
  }, [chatMode]);

  const handleDeleteConversation = useCallback(async (id: string) => {
    if (typeof deleteConversation !== "function") return;
    try {
      await deleteConversation(id, chatMode);
      setConversations((prev) => prev.filter((item) => item.id !== id));
      if (conversationId === id) {
        setConversationId(undefined);
        setMessages([]);
      }
      toast.success("Đã xóa cuộc trò chuyện.");
    } catch {
      toast.error("Không thể xóa cuộc trò chuyện.");
    }
  }, [chatMode, conversationId]);

  const toggleHistory = useCallback(() => {
    setShowHistory((open) => {
      const next = !open;
      if (next) void refreshConversations();
      return next;
    });
  }, [refreshConversations]);

  const submitMessageText = async (rawMessage: string) => {
    const message = rawMessage.trim();
    if (!auth.isAuthenticated || isSending || !message || message.length > MAX_MESSAGE_LENGTH) return;

    const version = requestVersion.current;
    const previousConversationId = conversationId;
    setInput("");
    setShowHistory(false);
    setStatusMessage("Trợ lý đang trả lời…");
    setStreamingAnswer("");
    const messageId = ++nextMessageId.current;
    setMessages((current) => [
      ...current,
      { id: messageId, role: "user", content: message },
    ]);
    setIsSending(true);

    try {
      const response =
        typeof sendMessageStream === "function"
          ? await sendMessageStream(
              message,
              previousConversationId,
              (status) => {
                if (version === requestVersion.current && status.message) {
                  setStatusMessage(status.message);
                }
              },
              (delta) => {
                if (version === requestVersion.current && delta) {
                  setStreamingAnswer((prev) => prev + delta);
                }
              },
              chatMode,
            )
          : await sendMessage(message, previousConversationId, chatMode);
      if (version !== requestVersion.current) return;
      setStreamingAnswer("");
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
      setStreamingAnswer("");
      setInput(message);
      toast.error(
        cause instanceof ApiError && cause.status === 401
          ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
          : "Không thể gửi tin nhắn lúc này. Vui lòng thử lại.",
      );
      setMessages((current) => current.filter((item) => item.id !== messageId));
    } finally {
      if (version === requestVersion.current) {
        setIsSending(false);
        setStreamingAnswer("");
        setStatusMessage("Trợ lý đang trả lời…");
      }
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await submitMessageText(input);
  };

  return (
    <div className="chat-widget">
      {isOpen && (
        <section
          id="chat-panel"
          className={`chat-panel${isExpanded ? " chat-panel-expanded" : ""}`}
          aria-label={assistantTitle}
        >
          <header className="chat-header">
            <span className="chat-avatar" aria-hidden="true"><Bot size={20} /></span>
            <div className="chat-heading">
              <strong>{assistantTitle}</strong>
              <span>{assistantSubtitle}</span>
            </div>
            {auth.isAuthenticated && (
              <>
                <button
                  className="chat-icon-button"
                  type="button"
                  aria-label={isExpanded ? "Thu nhỏ khung chat" : "Mở rộng khung chat"}
                  title={isExpanded ? "Thu nhỏ khung chat" : "Mở rộng khung chat"}
                  aria-pressed={isExpanded}
                  onClick={() => setIsExpanded((expanded) => !expanded)}
                >
                  {isExpanded ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
                </button>
                <button
                  className="chat-icon-button"
                  type="button"
                  aria-label="Lịch sử trò chuyện"
                  title="Lịch sử trò chuyện"
                  onClick={toggleHistory}
                >
                  <History size={18} />
                </button>
                <button
                  className="chat-icon-button"
                  type="button"
                  aria-label="Cuộc trò chuyện mới"
                  title="Cuộc trò chuyện mới"
                  onClick={startNewConversation}
                >
                  <Plus size={18} />
                </button>
              </>
            )}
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
            ) : showHistory ? (
              <section className="chat-history" aria-label="Danh sách cuộc trò chuyện">
                <div className="chat-history-header">
                  <strong>Cuộc trò chuyện gần đây</strong>
                  <button
                    type="button"
                    className="chat-history-close"
                    onClick={() => setShowHistory(false)}
                  >
                    Quay lại
                  </button>
                </div>
                {isLoadingHistory ? (
                  <p className="chat-status">Đang tải lịch sử…</p>
                ) : conversations.length === 0 ? (
                  <p className="chat-welcome">Chưa có cuộc trò chuyện nào được lưu.</p>
                ) : (
                  <ul className="chat-history-list">
                    {conversations.map((item) => (
                      <li key={item.id} className="chat-history-item">
                        <button
                          type="button"
                          className="chat-history-select"
                          onClick={() => void openConversation(item.id)}
                        >
                          <strong>{item.title}</strong>
                          <small>{item.message_count} tin nhắn</small>
                        </button>
                        <button
                          type="button"
                          className="chat-history-delete"
                          aria-label={`Xóa cuộc trò chuyện ${item.title}`}
                          onClick={() => void handleDeleteConversation(item.id)}
                        >
                          <Trash2 size={15} />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            ) : (
              <>
                {messages.length === 0 && (
                  <div className="chat-welcome">
                    <p>{welcomeMessage}</p>
                    <div className="chat-quick-prompts" aria-label="Gợi ý câu hỏi nhanh">
                      {quickPrompts.map((prompt) => (
                        <button
                          key={prompt}
                          type="button"
                          className="chat-quick-prompt"
                          disabled={isSending}
                          onClick={() => void submitMessageText(prompt)}
                        >
                          {prompt}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {messages.map((message) => (
                  <article className={`chat-message chat-message-${message.role}`} key={message.id}>
                    {message.role === "assistant" ? (
                      <AssistantMarkdown content={message.content} />
                    ) : (
                      <p>{message.content}</p>
                    )}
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
                            <span>
                              <strong>{shop.name}</strong>
                              {shop.is_on_vacation && (
                                <small className="chat-shop-badge">Tạm nghỉ bán</small>
                              )}
                            </span>
                          </Link>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
                {isSending && streamingAnswer && (
                  <article className="chat-message chat-message-assistant" aria-live="polite">
                    <AssistantMarkdown content={streamingAnswer} />
                  </article>
                )}
                {isSending && !streamingAnswer && (
                  <p className="chat-status" role="status">{statusMessage}</p>
                )}
                <div ref={messagesEndRef} />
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
        aria-label={isOpen ? `Đóng ${assistantTitle.toLowerCase()}` : `Mở ${assistantTitle.toLowerCase()}`}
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
