import { Bot, ChevronDown, History, Maximize2, Minimize2, Plus } from "lucide-react";

interface ChatHeaderProps {
  title: string;
  subtitle: string;
  isGuest: boolean;
  isExpanded: boolean;
  onToggleExpand: () => void;
  onToggleHistory: () => void;
  onNewConversation: () => void;
  onClose: () => void;
}

export function ChatHeader({
  title,
  subtitle,
  isGuest,
  isExpanded,
  onToggleExpand,
  onToggleHistory,
  onNewConversation,
  onClose,
}: ChatHeaderProps) {
  return (
    <header className="chat-header">
      <span className="chat-avatar" aria-hidden="true"><Bot size={20} /></span>
      <div className="chat-heading">
        <strong>{title}</strong>
        <span>{subtitle}</span>
      </div>
      <button
        className="chat-icon-button"
        type="button"
        aria-label={isExpanded ? "Thu nhỏ khung chat" : "Mở rộng khung chat"}
        title={isExpanded ? "Thu nhỏ khung chat" : "Mở rộng khung chat"}
        aria-pressed={isExpanded}
        onClick={onToggleExpand}
      >
        {isExpanded ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
      </button>
      {!isGuest && (
        <button
          className="chat-icon-button"
          type="button"
          aria-label="Lịch sử trò chuyện"
          title="Lịch sử trò chuyện"
          onClick={onToggleHistory}
        >
          <History size={18} />
        </button>
      )}
      <button
        className="chat-icon-button"
        type="button"
        aria-label="Cuộc trò chuyện mới"
        title="Cuộc trò chuyện mới"
        onClick={onNewConversation}
      >
        <Plus size={18} />
      </button>
      <button
        className="chat-icon-button"
        type="button"
        aria-label="Thu nhỏ trò chuyện"
        onClick={onClose}
      >
        <ChevronDown size={20} />
      </button>
    </header>
  );
}
