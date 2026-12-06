export type AiModeFilter = "all" | "customer" | "seller" | "admin";
export type AiStatusFilter = "all" | "ok" | "error";
export type AiFeedbackFilter = "all" | "up" | "down";

export interface AiModeBreakdown {
  turns: number;
  ok_turns: number;
  error_turns: number;
  active_users: number;
}

export interface AiDailyPoint {
  date: string;
  total_turns: number;
  customer_turns: number;
  seller_turns: number;
  error_turns: number;
  avg_latency_ms: number;
  total_tokens: number;
}

export interface AiToolUsageItem {
  tool_name: string;
  call_count: number;
}

export interface AiErrorCountItem {
  error_type: string;
  count: number;
}

export interface AiModelPromptItem {
  model: string;
  prompt_version: string;
  turns: number;
  error_turns: number;
  avg_latency_ms: number;
  total_tokens: number;
}

export interface AdminAiOverview {
  days: number;
  mode: AiModeFilter;
  generated_at: string;
  total_turns: number;
  ok_turns: number;
  error_turns: number;
  error_rate: number;
  active_users: number;
  total_conversations: number;
  total_messages: number;
  avg_turns_per_conversation: number;
  latency_avg_ms: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number;
  cache_hit_rate: number;
  avg_tool_rounds: number;
  total_tool_calls: number;
  total_tool_errors: number;
  tool_error_rate: number;
  feedback_up_count?: number;
  feedback_down_count?: number;
  satisfaction_rate?: number | null;
  by_mode: Record<string, AiModeBreakdown>;
  daily_series: AiDailyPoint[];
  tool_usage: AiToolUsageItem[];
  errors_by_type: AiErrorCountItem[];
  by_model_prompt: AiModelPromptItem[];
}

export interface AdminAiTurnRead {
  id: string;
  trace_id: string;
  mode: "customer" | "seller" | "admin";
  status: "ok" | "error";
  error_type: string | null;
  model: string;
  prompt_version: string;
  duration_ms: number;
  tool_rounds: number;
  tools_used: string[];
  tool_errors: number;
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number;
  products_returned: number;
  shops_returned: number;
  user_feedback?: "up" | "down" | null;
  feedback_note?: string | null;
  created_at: string;
}

export interface AdminAiTurnPage {
  items: AdminAiTurnRead[];
  page: number;
  page_size: number;
  total: number;
  available_error_types: string[];
}

export interface AdminAiTurnsQuery {
  page?: number;
  page_size?: number;
  mode?: AiModeFilter;
  status?: AiStatusFilter;
  error_type?: string;
  date_from?: string;
  date_to?: string;
}
