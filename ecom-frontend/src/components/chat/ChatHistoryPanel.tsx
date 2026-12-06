import { Trash2 } from "lucide-react";
import type { ConversationSummary } from "../../lib/api/services/chatService";

interface ChatHistoryPanelProps {
  conversations: ConversationSummary[];
  isLoading: boolean;
  onClose: () => void;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

export function ChatHistoryPanel({
  conversations,
  isLoading,
  onClose,
  onOpen,
  onDelete,
}: ChatHistoryPanelProps) {
  return (
    <section className="chat-history" aria-label="Danh sách cuộc trò chuyện">
      <div className="chat-history-header">
        <strong>Cuộc trò chuyện gần đây</strong>
        <button type="button" className="chat-history-close" onClick={onClose}>
          Quay lại
        </button>
      </div>
      {isLoading ? (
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
                onClick={() => onOpen(item.id)}
              >
                <strong>{item.title}</strong>
                <small>{item.message_count} tin nhắn</small>
              </button>
              <button
                type="button"
                className="chat-history-delete"
                aria-label={`Xóa cuộc trò chuyện ${item.title}`}
                onClick={() => onDelete(item.id)}
              >
                <Trash2 size={15} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
