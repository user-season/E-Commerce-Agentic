import { apiDelete, apiGet, apiPost, refreshAccessToken } from "../client";
import { ApiError, throwIfNotOk } from "../errors";
import { tokenStore } from "../tokenStore";

export type ChatMode = "customer" | "seller";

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
  mode?: ChatMode;
  answer: string;
  products: ChatProduct[];
  shops: ChatShop[];
  applied_filters?: Record<string, unknown>;
  clarification?: string | null;
  comparison?: Array<Record<string, unknown>>;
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

function agentUrl(path: string): string {
  return new URL(`/agent/api/v1${path}`, window.location.origin).href;
}

export async function sendMessage(
  message: string,
  conversationId?: string,
  mode: ChatMode = "customer",
): Promise<ChatResponse> {
  return apiPost<ChatResponse>(
    agentUrl("/chat/messages"),
    {
      message,
      ...(mode === "seller" ? { mode } : {}),
      ...(conversationId ? { conversation_id: conversationId } : {}),
    },
  );
}

function parseSseBlock(block: string): { event: string; data: string } | null {
  const lines = block.split(/\r?\n/);
  let event = "message";
  const dataLines: string[] = [];
  for (const line of lines) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (dataLines.length === 0) return null;
  return { event, data: dataLines.join("\n") };
}

export async function sendMessageStream(
  message: string,
  conversationId: string | undefined,
  onStatus?: (status: ChatStatusEvent) => void,
  onDelta?: (delta: string) => void,
  mode: ChatMode = "customer",
): Promise<ChatResponse> {
  const url = agentUrl("/chat/messages/stream");
  const body = JSON.stringify({
    message,
    ...(mode === "seller" ? { mode } : {}),
    ...(conversationId ? { conversation_id: conversationId } : {}),
  });

  const doFetch = (token: string | null) =>
    fetch(url, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body,
    });

  const sentToken = tokenStore.get();
  const sentGeneration = tokenStore.generation();
  let response = await doFetch(sentToken);
  if (response.status === 401) {
    if (tokenStore.generation() !== sentGeneration) {
      throw new Error("Authentication operation superseded");
    }
    if (tokenStore.get() === sentToken) await refreshAccessToken(sentGeneration);
    if (tokenStore.generation() !== sentGeneration) {
      throw new Error("Authentication operation superseded");
    }
    response = await doFetch(tokenStore.get());
  }

  await throwIfNotOk(response);

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("text/event-stream") || !response.body) {
    return (await response.json()) as ChatResponse;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: ChatResponse | null = null;

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (value) {
        buffer += decoder.decode(value, { stream: !done });
        const parts = buffer.split(/\r?\n\r?\n/);
        buffer = parts.pop() ?? "";
        for (const part of parts) {
          const parsed = parseSseBlock(part);
          if (!parsed) continue;
          const payload = JSON.parse(parsed.data) as Record<string, unknown>;
          if (parsed.event === "status" && onStatus) {
            onStatus({
              stage: String(payload.stage ?? "working"),
              message: String(payload.message ?? "Trợ lý đang xử lý…"),
              tool: typeof payload.tool === "string" ? payload.tool : undefined,
              tools: Array.isArray(payload.tools)
                ? payload.tools.filter((t): t is string => typeof t === "string")
                : undefined,
            });
          } else if (parsed.event === "delta" && onDelta) {
            if (typeof payload.text === "string" && payload.text) {
              onDelta(payload.text);
            }
          } else if (parsed.event === "done") {
            finalResult = payload as unknown as ChatResponse;
          } else if (parsed.event === "error") {
            const status = typeof payload.status === "number" ? payload.status : 503;
            const detail =
              typeof payload.detail === "string"
                ? payload.detail
                : "Assistant is temporarily unavailable";
            throw new ApiError(status, detail);
          }
        }
      }
      if (done) break;
    }
  } finally {
    reader.releaseLock();
  }

  if (!finalResult) {
    throw new ApiError(503, "Assistant stream ended unexpectedly");
  }
  return finalResult;
}

export async function listConversations(
  limit = 20,
  mode: ChatMode = "customer",
): Promise<ConversationSummary[]> {
  return apiGet<ConversationSummary[]>(agentUrl("/chat/conversations"), {
    params: { limit, mode },
  });
}

export async function getConversation(
  conversationId: string,
  mode: ChatMode = "customer",
): Promise<ConversationDetail> {
  return apiGet<ConversationDetail>(agentUrl(`/chat/conversations/${conversationId}`), {
    params: { mode },
  });
}

export async function deleteConversation(
  conversationId: string,
  mode: ChatMode = "customer",
): Promise<void> {
  return apiDelete(agentUrl(`/chat/conversations/${conversationId}`), {
    params: { mode },
  });
}
