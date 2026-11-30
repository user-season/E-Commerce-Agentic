import type { RefObject } from "react";
import { Link } from "react-router";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { ChatActionCard } from "./ChatActionCard";
import {
  AssistantMarkdown,
  displayLabel,
  displayValue,
  productHeading,
  type ChatMessage,
} from "./chatHelpers";

interface ChatMessageListProps {
  messages: ChatMessage[];
  welcomeMessage: string;
  quickPrompts: string[];
  isGuest: boolean;
  isSending: boolean;
  statusMessage: string;
  streamingAnswer: string;
  messagesEndRef: RefObject<HTMLDivElement | null>;
  onQuickPrompt: (prompt: string) => void;
  onLoginClick: () => void;
  onConfirmAction: (messageId: number) => void;
  onCancelAction: (messageId: number) => void;
  onFeedback: (messageId: number, value: "up" | "down") => void;
}

export function ChatMessageList({
  messages,
  welcomeMessage,
  quickPrompts,
  isGuest,
  isSending,
  statusMessage,
  streamingAnswer,
  messagesEndRef,
  onQuickPrompt,
  onLoginClick,
  onConfirmAction,
  onCancelAction,
  onFeedback,
}: ChatMessageListProps) {
  return (
    <>
      {isGuest && (
        <div className="chat-guest-banner">
          <span>Đăng nhập để xem đơn hàng, giỏ hàng &amp; lưu lịch sử chat.</span>
          <button type="button" onClick={onLoginClick}>Đăng nhập</button>
        </div>
      )}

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
                onClick={() => onQuickPrompt(prompt)}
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
                <article
                  className="chat-comparison-item"
                  key={
                    typeof product.id === "string"
                      ? product.id
                      : `${productHeading(product, index)}-${index}`
                  }
                >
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
                <Link className="chat-product" to={`/products/${product.id}`} key={product.id}>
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
          {message.pendingAction && (
            <ChatActionCard
              action={message.pendingAction}
              status={message.actionStatus}
              resultMessage={message.actionMessage}
              onConfirm={() => onConfirmAction(message.id)}
              onCancel={() => onCancelAction(message.id)}
            />
          )}
          {!isGuest && message.role === "assistant" && message.traceId && (
            <div className="chat-feedback-row" aria-label="Đánh giá câu trả lời">
              <button
                type="button"
                className={`chat-feedback-btn${message.feedback === "up" ? " is-active" : ""}`}
                aria-label="Hữu ích"
                aria-pressed={message.feedback === "up"}
                onClick={() => onFeedback(message.id, "up")}
              >
                <ThumbsUp size={13} />
              </button>
              <button
                type="button"
                className={`chat-feedback-btn${message.feedback === "down" ? " is-active" : ""}`}
                aria-label="Chưa hữu ích"
                aria-pressed={message.feedback === "down"}
                onClick={() => onFeedback(message.id, "down")}
              >
                <ThumbsDown size={13} />
              </button>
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
  );
}
