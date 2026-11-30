import type { ConversationRead } from "../../../lib/api/services/sellerService";
import { getLastMessagePreview } from "../utils/messages";
import "../../../styles/inbox.css";

interface InboxThreadListProps {
  conversations: ConversationRead[];
  activeId: string | null;
  currentUserId?: string;
  mode: "customer" | "seller";
  onSelect: (conversation: ConversationRead) => void;
}

export function InboxThreadList({
  conversations,
  activeId,
  currentUserId,
  mode,
  onSelect,
}: InboxThreadListProps) {
  return (
    <aside className="inbox-sidebar" aria-label="Danh sách cuộc trò chuyện">
      <div className="inbox-sidebar-header">
        <strong>Hộp thư ({conversations.length})</strong>
      </div>
      <div className="inbox-list" role="listbox" aria-label="Người đã nhắn tin">
        {conversations.map((item) => {
          const title = mode === "customer" ? item.shop_name : item.customer_name;
          const subtitle = mode === "seller" && item.customer_email ? item.customer_email : null;
          const initial = (title.trim()[0] || "?").toUpperCase();
          const preview = getLastMessagePreview(item.messages, currentUserId);
          const isActive = item.id === activeId;

          return (
            <button
              key={item.id}
              type="button"
              role="option"
              aria-selected={isActive}
              data-conversation-id={item.id}
              data-shop-id={item.shop_id}
              className={`inbox-item${isActive ? " is-active" : ""}`}
              onClick={() => onSelect(item)}
            >
              <span className="inbox-avatar" aria-hidden="true">{initial}</span>
              <span className="inbox-item-body">
                <span className="inbox-item-top">
                  <strong className="inbox-item-name">{title}</strong>
                  {preview.time && <time className="inbox-item-time">{preview.time}</time>}
                </span>
                {subtitle && <small className="inbox-item-sub">{subtitle}</small>}
                <span className="inbox-item-preview">{preview.text}</span>
              </span>
            </button>
          );
        })}
      </div>
    </aside>
  );
}
