import { Bot, ChevronDown, History, Maximize2, Minimize2, Plus } from "lucide-react";
import type { ChatMode } from "../../lib/api/services/chatService";
import { MODE_SHORT_LABELS } from "./chatHelpers";

interface ChatHeaderProps {
  title: string;
  subtitle: string;
  isAuthenticated: boolean;
  isExpanded: boolean;
  allowedModes: ChatMode[];
  activeMode: ChatMode;
  onSelectMode: (mode: ChatMode) => void;
  onToggleExpand: () => void;
  onToggleHistory: () => void;
  onNewConversation: () => void;
  onClose: () => void;
}

export function ChatHeader({
  title,
  subtitle,
  isAuthenticated,
  isExpanded,
  allowedModes,
  activeMode,
  onSelectMode,
  onToggleExpand,
  onToggleHistory,
  onNewConversation,
  onClose,
}: ChatHeaderProps) {
  return (
    <>
      <header className="chat-header">
        <span className="chat-avatar" aria-hidden="true"><Bot size={20} /></span>
        <div className="chat-heading">
          <strong>{title}</strong>
          <span>{subtitle}</span>
        </div>
        {isAuthenticated && (
          <>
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
            <button
              className="chat-icon-button"
              type="button"
              aria-label="Lịch sử trò chuyện"
              title="Lịch sử trò chuyện"
              onClick={onToggleHistory}
            >
              <History size={18} />
            </button>
            <button
              className="chat-icon-button"
              type="button"
              aria-label="Cuộc trò chuyện mới"
              title="Cuộc trò chuyện mới"
              onClick={onNewConversation}
            >
              <Plus size={18} />
            </button>
          </>
        )}
        <button
          className="chat-icon-button"
          type="button"
          aria-label="Thu nhỏ trò chuyện"
          onClick={onClose}
        >
          <ChevronDown size={20} />
        </button>
      </header>
      {isAuthenticated && allowedModes.length > 1 && (
        <div className="chat-mode-switcher" role="tablist" aria-label="Chế độ trợ lý">
          {allowedModes.map((mode) => (
            <button
              key={mode}
              type="button"
              role="tab"
              aria-selected={activeMode === mode}
              className={`chat-mode-pill${activeMode === mode ? " is-active" : ""}`}
              onClick={() => onSelectMode(mode)}
            >
              {MODE_SHORT_LABELS[mode]}
            </button>
          ))}
        </div>
      )}
    </>
  );
}
