import type { MessageRead } from "../../../lib/api/services/sellerService";

/** Merge a history window or a committed POST response without duplicating messages. */
export function mergeMessages(current: MessageRead[], incoming: MessageRead[]): MessageRead[] {
  const unique = new Map(current.map((message) => [message.id, message]));
  incoming.forEach((message) => unique.set(message.id, message));
  return [...unique.values()].sort((left, right) =>
    left.created_at.localeCompare(right.created_at) || left.id.localeCompare(right.id));
}
