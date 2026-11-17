import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/lib/api/errors";
import { tokenStore } from "../src/lib/api/tokenStore";
import { sendMessage } from "../src/lib/api/services/chatService";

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
      "http://localhost:5173/agent/api/v1/chat/messages",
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
