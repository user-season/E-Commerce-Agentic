import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { Bot, ChevronDown, Send, X } from "lucide-react";
import { useAuth } from "../../app/providers/AuthProvider";
import { ApiError } from "../../lib/api/errors";
import {
  sendMessage,
  type ChatProduct,
} from "../../lib/api/services/chatService";

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  products?: ChatProduct[];
};

const MAX_MESSAGE_LENGTH = 4000;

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
                              <small>{product.min_price.toLocaleString("vi-VN")}₫</small>
                            </span>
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
