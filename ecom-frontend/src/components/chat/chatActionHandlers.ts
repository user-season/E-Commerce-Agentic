import type { Dispatch, SetStateAction } from "react";
import { toast } from "../../lib/toast";
import {
  deleteConversation,
  executeChatAction,
  getConversation,
  sendGuestMessageStream,
  sendMessage,
  sendMessageStream,
  submitChatFeedback,
  type ChatMode,
  type ChatResponse,
  type ConversationSummary,
  type PageContext,
} from "../../lib/api/services/chatService";
import type { ChatMessage } from "./chatHelpers";

export async function dispatchChatTurn(params: {
  message: string;
  isGuest: boolean;
  chatMode: ChatMode;
  conversationId?: string;
  guestHistory: Array<{ role: "user" | "assistant"; content: string }>;
  pageContext: PageContext;
  onStatus: (status: { message?: string }) => void;
  onDelta: (delta: string) => void;
}): Promise<ChatResponse> {
  const { message, isGuest, chatMode, conversationId, guestHistory, pageContext, onStatus, onDelta } = params;
  if (isGuest) {
    return sendGuestMessageStream(message, guestHistory, onStatus, onDelta, pageContext);
  }
  if (typeof sendMessageStream === "function") {
    return sendMessageStream(message, conversationId, onStatus, onDelta, chatMode, pageContext);
  }
  return sendMessage(message, conversationId, chatMode, pageContext);
}

export function buildAssistantMessage(id: number, response: ChatResponse): ChatMessage {
  return {
    id,
    role: "assistant",
    content: response.answer,
    traceId: response.trace_id,
    products: response.products,
    shops: response.shops,
    appliedFilters: response.applied_filters,
    clarification: response.clarification,
    comparison: response.comparison,
    pendingAction: response.pending_action,
    actionStatus: response.pending_action ? "pending" : undefined,
  };
}

export async function confirmChatAction(
  messageId: number,
  messages: ChatMessage[],
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>,
): Promise<void> {
  const target = messages.find((m) => m.id === messageId);
  if (!target?.pendingAction || typeof executeChatAction !== "function") return;
  setMessages((prev) =>
    prev.map((m) => (m.id === messageId ? { ...m, actionStatus: "executing" } : m)),
  );
  try {
    const result = await executeChatAction(
      target.pendingAction.action_id,
      target.pendingAction.action_type,
      target.pendingAction.payload,
    );
    setMessages((prev) =>
      prev.map((m) =>
        m.id === messageId
          ? { ...m, actionStatus: result.success ? "done" : "error", actionMessage: result.message }
          : m,
      ),
    );
    if (result.success) toast.success(result.message);
    else toast.error(result.message);
  } catch {
    setMessages((prev) =>
      prev.map((m) =>
        m.id === messageId
          ? { ...m, actionStatus: "error", actionMessage: "Không thể thực hiện thao tác." }
          : m,
      ),
    );
    toast.error("Không thể thực hiện thao tác.");
  }
}

export function cancelChatAction(
  messageId: number,
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>,
): void {
  setMessages((prev) =>
    prev.map((m) =>
      m.id === messageId
        ? { ...m, actionStatus: "cancelled", actionMessage: "Đã hủy thao tác." }
        : m,
    ),
  );
}

export async function sendTurnFeedback(
  messageId: number,
  value: "up" | "down",
  messages: ChatMessage[],
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>,
): Promise<void> {
  const target = messages.find((m) => m.id === messageId);
  if (!target?.traceId || typeof submitChatFeedback !== "function") return;
  setMessages((prev) =>
    prev.map((m) => (m.id === messageId ? { ...m, feedback: value } : m)),
  );
  try {
    await submitChatFeedback(target.traceId, value);
  } catch {
    toast.error("Không thể lưu đánh giá lúc này.");
  }
}

export async function loadSavedConversation(
  id: string,
  chatMode: ChatMode,
  nextId: () => number,
): Promise<{ id: string; messages: ChatMessage[] } | null> {
  if (typeof getConversation !== "function") return null;
  try {
    const detail = await getConversation(id, chatMode);
    return {
      id: detail.id,
      messages: detail.messages.map((item) => ({
        id: nextId(),
        role: item.role,
        content: item.content,
      })),
    };
  } catch {
    toast.error("Không thể tải lịch sử cuộc trò chuyện.");
    return null;
  }
}

export async function removeSavedConversation(
  id: string,
  chatMode: ChatMode,
  setConversations: Dispatch<SetStateAction<ConversationSummary[]>>,
): Promise<boolean> {
  if (typeof deleteConversation !== "function") return false;
  try {
    await deleteConversation(id, chatMode);
    setConversations((prev) => prev.filter((item) => item.id !== id));
    toast.success("Đã xóa cuộc trò chuyện.");
    return true;
  } catch {
    toast.error("Không thể xóa cuộc trò chuyện.");
    return false;
  }
}
