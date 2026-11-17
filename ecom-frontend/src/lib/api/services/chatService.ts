import { apiPost } from "../client";

export interface ChatProduct {
  id: string;
  name: string;
  slug: string;
  category_id: string;
  min_price: number;
  average_rating: number;
  review_count: number;
  sold_count: number;
  thumbnail_url: string | null;
  selected_variant: Record<string, unknown>;
}

export interface ChatResponse {
  conversation_id: string;
  answer: string;
  products: ChatProduct[];
  applied_filters?: Record<string, unknown>;
  clarification?: string | null;
  comparison?: Array<Record<string, unknown>>;
}

export async function sendMessage(
  message: string,
  conversationId?: string,
): Promise<ChatResponse> {
  return apiPost<ChatResponse>(
    new URL("/agent/api/v1/chat/messages", window.location.origin).href,
    {
      message,
      ...(conversationId ? { conversation_id: conversationId } : {}),
    },
  );
}
