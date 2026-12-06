import type { PendingAction } from "../../lib/api/services/chatService";
import type { ActionStatus } from "./chatHelpers";

interface ChatActionCardProps {
  action: PendingAction;
  status?: ActionStatus;
  resultMessage?: string;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ChatActionCard({
  action,
  status = "pending",
  resultMessage,
  onConfirm,
  onCancel,
}: ChatActionCardProps) {
  const isBusy = status === "executing";
  const isPending = status === "pending" || isBusy;

  return (
    <div className="chat-action-card" role="region" aria-label={action.title}>
      <strong>{action.title}</strong>
      <p>{action.summary}</p>
      {isPending ? (
        <div className="chat-action-buttons">
          <button
            type="button"
            className="chat-action-confirm"
            disabled={isBusy}
            onClick={onConfirm}
          >
            {isBusy ? "Đang thực hiện…" : "Xác nhận"}
          </button>
          <button
            type="button"
            className="chat-action-cancel"
            disabled={isBusy}
            onClick={onCancel}
          >
            Hủy
          </button>
        </div>
      ) : (
        <span className={`chat-action-status chat-action-status-${status}`}>
          {resultMessage || (status === "cancelled" ? "Đã hủy thao tác." : "Đã hoàn tất.")}
        </span>
      )}
    </div>
  );
}
