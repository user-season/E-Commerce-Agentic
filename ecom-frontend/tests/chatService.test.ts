import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/lib/api/errors";
import { tokenStore } from "../src/lib/api/tokenStore";
import {
  deleteConversation,
  getConversation,
  listConversations,
  sendMessage,
  sendMessageStream,
} from "../src/lib/api/services/chatService";

const response = {
  conversation_id: "conversation-1",
  answer: "Đây là sản phẩm phù hợp.",
  products: [
    {
      id: "product-1",
      name: "Tai nghe",
      slug: "tai-nghe",
      category_id: "category-1",
      min_price: 950000,
      average_rating: 4.8,
      review_count: 12,
      sold_count: 30,
      thumbnail_url: null,
      selected_variant: {},
    },
  ],
  applied_filters: { brand: "Sony", max_price: 25000000 },
  clarification: "Bạn cần màu nào?",
  comparison: [{ name: "Tai nghe", price: 950000 }],
};

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  vi.stubGlobal("window", { location: { origin: "http://localhost:5173" } });
  tokenStore.set("customer-access-token");
});

afterEach(() => {
  tokenStore.clear();
  vi.unstubAllGlobals();
});

describe("chatService.sendMessage", () => {
  it("sends an authenticated first message and returns the assistant response", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(response));
    vi.stubGlobal("fetch", fetchMock);

    await expect(sendMessage("Tìm tai nghe")).resolves.toEqual(response);

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/assistant/chat/messages",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        headers: expect.objectContaining({
          Authorization: "Bearer customer-access-token",
          "Content-Type": "application/json",
        }),
        body: JSON.stringify({ message: "Tìm tai nghe" }),
      }),
    );
  });

  it("sends the existing conversation id on follow-up messages", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(response));
    vi.stubGlobal("fetch", fetchMock);

    await sendMessage("Còn lựa chọn nào khác?", "conversation-1");

    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toEqual({
      message: "Còn lựa chọn nào khác?",
      conversation_id: "conversation-1",
    });
  });

  it("surfaces assistant service errors to the caller", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: "Assistant is temporarily unavailable" }, 503),
      ),
    );

    await expect(sendMessage("Tìm tai nghe")).rejects.toMatchObject({
      constructor: ApiError,
      status: 503,
      message: "Assistant is temporarily unavailable",
    });
  });
});

describe("chatService streaming and conversation history", () => {
  it("parses SSE status and delta events and resolves the done payload", async () => {
    const encoder = new TextEncoder();
    const ssePayload = [
      'event: status\ndata: {"stage":"tool","tool":"search_products","message":"Đang tìm kiếm..."}\n\n',
      'event: delta\ndata: {"text":"Đây là "}\n\n',
      'event: delta\ndata: {"text":"sản phẩm phù hợp."}\n\n',
      `event: done\ndata: ${JSON.stringify(response)}\n\n`,
    ].join("");
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(encoder.encode(ssePayload));
        controller.close();
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(stream, {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        }),
      ),
    );

    const statuses: string[] = [];
    const deltas: string[] = [];
    const result = await sendMessageStream(
      "Tìm tai nghe",
      undefined,
      (status) => {
        statuses.push(status.message);
      },
      (delta) => {
        deltas.push(delta);
      },
    );

    expect(statuses).toEqual(["Đang tìm kiếm..."]);
    expect(deltas.join("")).toBe("Đây là sản phẩm phù hợp.");
    expect(result).toEqual(response);
  });

  it("lists, loads, and deletes saved conversations", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse([{ id: "c1", title: "Tìm tai nghe", message_count: 2, created_at: "t", updated_at: "t" }]),
      )
      .mockResolvedValueOnce(
        jsonResponse({ id: "c1", messages: [{ role: "user", content: "Tìm tai nghe" }], created_at: "t" }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const list = await listConversations(10);
    expect(list).toHaveLength(1);
    const detail = await getConversation("c1");
    expect(detail.messages[0].content).toBe("Tìm tai nghe");
    await deleteConversation("c1");
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("forwards seller mode on message, stream, and conversation history endpoints", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ ...response, mode: "seller" }))
      .mockResolvedValueOnce(jsonResponse([]))
      .mockResolvedValueOnce(
        jsonResponse({ id: "s1", mode: "seller", messages: [], created_at: "t" }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    await sendMessage("Kiểm tra tồn kho", undefined, "seller");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toEqual({
      message: "Kiểm tra tồn kho",
      mode: "seller",
    });

    await listConversations(15, "seller");
    expect(fetchMock.mock.calls[1][0]).toBe(
      "http://localhost:8000/api/v1/assistant/chat/conversations?limit=15&mode=seller",
    );

    await getConversation("s1", "seller");
    expect(fetchMock.mock.calls[2][0]).toBe(
      "http://localhost:8000/api/v1/assistant/chat/conversations/s1?mode=seller",
    );

    await deleteConversation("s1", "seller");
    expect(fetchMock.mock.calls[3][0]).toBe(
      "http://localhost:8000/api/v1/assistant/chat/conversations/s1?mode=seller",
    );
  });
});
