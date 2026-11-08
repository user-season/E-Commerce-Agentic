import { useRef, useState } from "react";
import { getConversationMessages, type MessageRead } from "../../../lib/api/services/sellerService";

export function MessageHistoryButton({ conversationId, oldestId, onMessages, onError }: {
  conversationId: string; oldestId?: string;
  onMessages: (messages: MessageRead[]) => void; onError: (message: string) => void;
}) {
  const lock = useRef(false);
  const [loading, setLoading] = useState(false);
  const [exhausted, setExhausted] = useState(false);
  const load = async () => {
    if (!oldestId || lock.current || exhausted) return;
    lock.current = true; setLoading(true);
    try {
      const messages = await getConversationMessages(conversationId, oldestId);
      onMessages(messages);
      setExhausted(messages.length < 50);
    } catch { onError("Không thể tải tin nhắn cũ. Vui lòng thử lại."); }
    finally { lock.current = false; setLoading(false); }
  };
  return <button type="button" className="mini-link" disabled={!oldestId || loading || exhausted} onClick={() => void load()}>
    {loading ? "Đang tải…" : exhausted ? "Đã tải hết lịch sử" : "Tải tin nhắn cũ hơn"}
  </button>;
}
