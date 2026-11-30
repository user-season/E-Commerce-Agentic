export type ChatMode = "customer" | "seller" | "admin" | "guest";

export interface PageContext {
  pathname: string;
  product_id?: string | null;
  shop_id?: string | null;
  order_id?: string | null;
}

export interface PendingAction {
  action_id: string;
  action_type: string;
  title: string;
  summary: string;
  payload: Record<string, unknown>;
}

export interface ActionExecuteResponse {
  action_id: string;
  action_type: string;
  success: boolean;
  message: string;
  data?: Record<string, unknown> | null;
}

export interface TurnFeedbackResponse {
  trace_id: string;
  rating: "up" | "down";
  note?: string | null;
}

export interface ChatShop {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  status: string;
  is_on_vacation?: boolean;
}

export interface ChatProduct {
  id: string;
  shop_id?: string | null;
  shop_name?: string | null;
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
  trace_id?: string | null;
  mode?: ChatMode;
  answer: string;
  products: ChatProduct[];
  shops: ChatShop[];
  applied_filters?: Record<string, unknown>;
  clarification?: string | null;
  comparison?: Array<Record<string, unknown>>;
  pending_action?: PendingAction | null;
}

export interface ChatStatusEvent {
  stage: string;
  message: string;
  tool?: string;
  tools?: string[];
}

export interface ConversationSummary {
  id: string;
  mode?: ChatMode;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface StoredChatMessage {
  role: "user" | "assistant";
  content: string;
  created_at?: string | null;
}

export interface ConversationDetail {
  id: string;
  mode?: ChatMode;
  messages: StoredChatMessage[];
  applied_filters?: Record<string, unknown>;
  created_at: string;
}
