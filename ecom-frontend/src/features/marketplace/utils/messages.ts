import type { MessageRead } from "../../../lib/api/services/sellerService";

/** Merge a history window or a committed POST response without duplicating messages. */
export function mergeMessages(current: MessageRead[], incoming: MessageRead[]): MessageRead[] {
  const unique = new Map(current.map((message) => [message.id, message]));
  incoming.forEach((message) => unique.set(message.id, message));
  return [...unique.values()].sort((left, right) =>
    left.created_at.localeCompare(right.created_at) || left.id.localeCompare(right.id));
}

export function truncateMessagePreview(text: string, maxLength = 48): string {
  const normalized = text.replace(/\s+/g, " ").trim();
  if (!normalized) return "Chưa có tin nhắn";
  if (normalized.length <= maxLength) return normalized;
  return `${normalized.slice(0, maxLength).trimEnd()}…`;
}

export function getLastMessagePreview(
  messages: MessageRead[],
  currentUserId?: string,
  maxLength = 48,
): { text: string; time: string } {
  const last = messages[messages.length - 1];
  if (!last) {
    return { text: "Chưa có tin nhắn", time: "" };
  }
  const prefix = currentUserId && last.sender_id === currentUserId ? "Bạn: " : "";
  const body = truncateMessagePreview(last.body, Math.max(12, maxLength - prefix.length));
  const date = new Date(last.created_at);
  const now = new Date();
  const isToday =
    date.getDate() === now.getDate() &&
    date.getMonth() === now.getMonth() &&
    date.getFullYear() === now.getFullYear();
  const time = Number.isNaN(date.getTime())
    ? ""
    : isToday
      ? date.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })
      : date.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" });
  return { text: `${prefix}${body}`, time };
}
