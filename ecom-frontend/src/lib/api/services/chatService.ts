import { apiDelete, apiGet, apiPost, refreshAccessToken } from "../client";
import { API_BASE_URL } from "../config";
import { ApiError, throwIfNotOk } from "../errors";
import { tokenStore } from "../tokenStore";
import type {
  ActionExecuteResponse,
  ChatMode,
  ChatResponse,
  ChatStatusEvent,
  ConversationDetail,
  ConversationSummary,
  PageContext,
  TurnFeedbackResponse,
} from "./chatTypes";

export * from "./chatTypes";

function assistantUrl(path: string): string {
  const base = API_BASE_URL.replace(/\/$/, "");
  return `${base}/assistant${path}`;
}

function buildChatBody(
  message: string,
  conversationId?: string,
  mode: ChatMode = "customer",
  pageContext?: PageContext,
): Record<string, unknown> {
  return {
    message,
    ...(mode !== "customer" ? { mode } : {}),
    ...(conversationId ? { conversation_id: conversationId } : {}),
    ...(pageContext ? { page_context: pageContext } : {}),
  };
}

export async function sendMessage(
  message: string,
  conversationId?: string,
  mode: ChatMode = "customer",
  pageContext?: PageContext,
): Promise<ChatResponse> {
  return apiPost<ChatResponse>(
    assistantUrl("/chat/messages"),
    buildChatBody(message, conversationId, mode, pageContext),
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

async function readChatSseStream(
  response: Response,
  onStatus?: (status: ChatStatusEvent) => void,
  onDelta?: (delta: string) => void,
): Promise<ChatResponse> {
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

export async function sendMessageStream(
  message: string,
  conversationId: string | undefined,
  onStatus?: (status: ChatStatusEvent) => void,
  onDelta?: (delta: string) => void,
  mode: ChatMode = "customer",
  pageContext?: PageContext,
): Promise<ChatResponse> {
  const url = assistantUrl("/chat/messages/stream");
  const body = JSON.stringify(buildChatBody(message, conversationId, mode, pageContext));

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
  return readChatSseStream(response, onStatus, onDelta);
}

export async function sendGuestMessageStream(
  message: string,
  history: Array<{ role: "user" | "assistant"; content: string }>,
  onStatus?: (status: ChatStatusEvent) => void,
  onDelta?: (delta: string) => void,
  pageContext?: PageContext,
): Promise<ChatResponse> {
  const response = await fetch(assistantUrl("/chat/guest/messages/stream"), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({
      message,
      history: history.slice(-8),
      ...(pageContext ? { page_context: pageContext } : {}),
    }),
  });
  await throwIfNotOk(response);
  return readChatSseStream(response, onStatus, onDelta);
}

export async function executeChatAction(
  actionId: string,
  actionType: string,
  payload: Record<string, unknown>,
): Promise<ActionExecuteResponse> {
  return apiPost<ActionExecuteResponse>(assistantUrl("/chat/actions/execute"), {
    action_id: actionId,
    action_type: actionType,
    payload,
  });
}

export async function submitChatFeedback(
  traceId: string,
  rating: "up" | "down",
  note?: string,
): Promise<TurnFeedbackResponse> {
  return apiPost<TurnFeedbackResponse>(assistantUrl("/feedback"), {
    trace_id: traceId,
    rating,
    ...(note ? { note } : {}),
  });
}

export async function listConversations(
  limit = 20,
  mode: ChatMode = "customer",
): Promise<ConversationSummary[]> {
  return apiGet<ConversationSummary[]>(assistantUrl("/chat/conversations"), {
    params: { limit, mode },
  });
}

export async function getConversation(
  conversationId: string,
  mode: ChatMode = "customer",
): Promise<ConversationDetail> {
  return apiGet<ConversationDetail>(assistantUrl(`/chat/conversations/${conversationId}`), {
    params: { mode },
  });
}

export async function deleteConversation(
  conversationId: string,
  mode: ChatMode = "customer",
): Promise<void> {
  return apiDelete(assistantUrl(`/chat/conversations/${conversationId}`), {
    params: { mode },
  });
}
