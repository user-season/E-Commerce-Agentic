import { afterEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import {
  listMyReviews,
  listReviewCandidates,
  listSellerReviews,
  replySellerReview,
} from "../src/lib/api/services/reviewsService";
import { ProductReviewInformation } from "../src/features/reviews/ProductReviewInformation";
import { CustomerReviewWorkspace } from "../src/features/reviews/CustomerReviewWorkspace";

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

afterEach(() => vi.unstubAllGlobals());

describe("seller reviews and product-page review API contracts", () => {
  it("fetches seller shop reviews with pagination, rating, reply, and search filters", async () => {
    const payload = {
      items: [],
      average_rating: 4.5,
      total_reviews: 2,
      unreplied_count: 1,
      page: 2,
      page_size: 10,
      total: 12,
      total_pages: 2,
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(payload));
    vi.stubGlobal("fetch", fetchMock);

    const result = await listSellerReviews("shop-123", {
      page: 2,
      page_size: 10,
      rating: 4,
      replied: false,
      search: " áo khoác ",
    });

    expect(result).toEqual(payload);
    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("/seller/shops/shop-123/reviews?");
    expect(url).toContain("page=2");
    expect(url).toContain("page_size=10");
    expect(url).toContain("rating=4");
    expect(url).toContain("replied=false");
    expect(url).toContain("search=");
  });

  it("posts seller reply payload to the shop review reply endpoint", async () => {
    const updated = {
      id: "rev-1",
      product_id: "prod-1",
      product_name: "Áo khoác",
      product_slug: "ao-khoac",
      order_item_id: "oi-1",
      order_number: "ORD-1",
      sku_snapshot: "SKU-1",
      author_name: "Nguyễn Văn A",
      rating: 5,
      comment: "Rất tốt",
      status: "visible",
      seller_reply: "Cảm ơn bạn!",
      seller_replied_at: "2026-11-27T08:00:00Z",
      created_at: "2026-11-27T07:00:00Z",
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(updated));
    vi.stubGlobal("fetch", fetchMock);

    const result = await replySellerReview("shop-123", "rev-1", "Cảm ơn bạn!");

    expect(result).toEqual(updated);
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toContain("/seller/shops/shop-123/reviews/rev-1/reply");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ reply: "Cảm ơn bạn!" });
  });

  it("scopes review candidates and user reviews by product_id for the product page", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({ items: [], page: 1, page_size: 100, total: 0, total_pages: 0 }),
      )
      .mockResolvedValueOnce(jsonResponse([]));
    vi.stubGlobal("fetch", fetchMock);

    await listReviewCandidates(1, 100, "prod-99");
    await listMyReviews("prod-99");

    expect(String(fetchMock.mock.calls[0][0])).toContain(
      "/reviews/candidates?page=1&page_size=100&product_id=prod-99",
    );
    expect(String(fetchMock.mock.calls[1][0])).toContain(
      "/reviews/me?product_id=prod-99",
    );
  });

  it("renders seller replies and review guidance inside the product reviews tab", () => {
    const item = {
      id: "product-id",
      slug: "real-product",
      name: "Real Product",
      category: "Áo",
      brand: "",
      image: "",
      gallery: [],
      price: 100000,
      rating: 5,
      reviews: 1,
      createdAt: "2026-01-01T00:00:00Z",
      sellerId: "shop-id",
      description: "Mô tả thật",
      highlights: [],
      specifications: [],
      variants: [],
    };
    const markup = renderToStaticMarkup(
      <MemoryRouter>
        <ProductReviewInformation
          product={item}
          shopName="NAOH Official"
          activeTab="reviews"
          isAuthenticated={false}
          reviewState={{
            reviews: [
              {
                id: "rev-1",
                rating: 5,
                comment: "Sản phẩm rất đẹp",
                created_at: "2026-11-27T07:00:00Z",
                seller_reply: "Cảm ơn quý khách đã tin tưởng NAOH!",
                seller_replied_at: "2026-11-27T08:00:00Z",
              },
            ],
            count: 1,
            rating: 5,
            ratingBreakdown: { "5": 1, "4": 0, "3": 0, "2": 0, "1": 0 },
            totalPages: 1,
            page: 1,
            setPage: vi.fn(),
            loading: false,
            error: null,
            refetch: vi.fn(),
          }}
        />
      </MemoryRouter>,
    );

    expect(markup).toContain("Sản phẩm rất đẹp");
    expect(markup).toContain("Phản hồi từ NAOH Official");
    expect(markup).toContain("Cảm ơn quý khách đã tin tưởng NAOH!");
    expect(markup).toContain("Đăng nhập");
  });

  it("directs customers from /account/reviews to the product page instead of rendering an inline review form", () => {
    const markup = renderToStaticMarkup(
      <MemoryRouter>
        <CustomerReviewWorkspace />
      </MemoryRouter>,
    );

    expect(markup).toContain("vào trang chi tiết sản phẩm");
    expect(markup).not.toContain("<form");
  });
});
