import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

const seam = vi.hoisted(() => ({
  isOpen: false,
  stateIndex: 0,
  auth: { user: null as { id: string; roles?: string[] } | null, isAuthenticated: false },
  navigate: vi.fn(),
  location: { pathname: "/", search: "" },
  messages: [] as Array<Record<string, unknown>>,
  isExpanded: false,
  selectedMode: null as string | null,
}));

vi.mock("react", async (importOriginal) => ({
  ...await importOriginal<typeof import("react")>(),
  useState: (initial: unknown) => {
    const index = seam.stateIndex++;
    const value = index === 0
      ? seam.isOpen
      : index === 2
        ? seam.messages
        : index === 10
          ? seam.isExpanded
          : index === 11
            ? seam.selectedMode
            : initial;
    return [typeof value === "function" ? value() : value, vi.fn()];
  },
  useEffect: vi.fn(),
  useRef: (initial: unknown) => ({ current: initial }),
}));
vi.mock("react-router", () => ({
  Link: ({ to, children, ...props }: { to: string; children: unknown }) => <a href={to} data-router-link="true" {...props}>{children as never}</a>,
  useNavigate: () => seam.navigate,
  useLocation: () => seam.location,
}));
vi.mock("../src/app/providers/AuthProvider", () => ({ useAuth: () => seam.auth }));
vi.mock("../src/lib/api/services/chatService", () => ({ sendMessage: vi.fn() }));

import { ChatWidget } from "../src/components/chat/ChatWidget";
import { displayValue } from "../src/components/chat/chatHelpers";

function renderWidget() {
  seam.stateIndex = 0;
  return renderToStaticMarkup(<ChatWidget />);
}

beforeEach(() => {
  seam.isOpen = false;
  seam.auth = { user: null, isAuthenticated: false };
  seam.location = { pathname: "/", search: "" };
  seam.messages = [];
  seam.isExpanded = false;
  seam.selectedMode = null;
});

describe("ChatWidget accessibility", () => {
  it("renders assistant Markdown with GFM tables and safe raw HTML", () => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;
    seam.messages = [{
      id: 1,
      role: "assistant",
      content: `**Chữ đậm**

| Tên | Giá |
| --- | ---: |
| Tai nghe | 950000₫ |

\`const answer = true\`

\`\`\`ts
const answer = true
\`\`\`

[Liên kết lỗi](javascript:alert(1))

[Quản lý đơn hàng](/seller/orders)

[External site](https://example.com)

<img src=x onerror=alert(1)>`,
    }];

    const markup = renderWidget();

    expect(markup).toContain("<strong>Chữ đậm</strong>");
    expect(markup).toContain('class="chat-markdown-table-wrapper"');
    expect(markup).toContain("<table>");
    expect(markup).toContain("<code>const answer = true</code>");
    expect(markup).toContain('<pre><code class="language-ts">const answer = true');
    expect(markup).toContain('role="region" aria-label="Bảng, có thể cuộn ngang" tabindex="0"');
    expect(markup).toContain('href="/seller/orders" data-router-link="true"');
    expect(markup).toContain('href="https://example.com"');
    expect(markup).not.toContain('href="javascript:alert(1)"');
    expect(markup).not.toContain("<img src=x onerror=");
    expect(markup).toContain("&lt;img src=x onerror=alert(1)&gt;");
  });

  it("shows a control to expand the chat when it is compact", () => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;

    const markup = renderWidget();

    expect(markup).not.toContain("chat-panel-expanded");
    expect(markup).toContain('aria-label="Mở rộng khung chat"');
  });

  it("shows a wide chat layout and a control to return to compact mode", () => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;
    seam.isExpanded = true;

    const markup = renderWidget();

    expect(markup).toContain("chat-panel-expanded");
    expect(markup).toContain('aria-label="Thu nhỏ khung chat"');
  });

  it("only references the chat panel while it is mounted", () => {
    const closedMarkup = renderWidget();
    expect(closedMarkup).not.toContain('aria-controls="chat-panel"');

    seam.isOpen = true;
    const openMarkup = renderWidget();
    expect(openMarkup).toContain('<section id="chat-panel"');
    expect(openMarkup).toContain('aria-controls="chat-panel"');
  });

  it("hides applied filters while preserving clarification and comparisons", () => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;
    seam.messages = [{
      id: 1,
      role: "assistant",
      content: "Đây là hai lựa chọn.",
      products: [],
      appliedFilters: { brand: "Sony", max_price: "25000000", in_stock: true },
      clarification: "Bạn cần màu nào?",
      comparison: [
        { name: "Tai nghe A", price: 950000 },
        { name: "Tai nghe B", price: 1100000 },
      ],
    }];

    const markup = renderWidget();

    expect(markup).not.toContain('aria-label="Điều kiện tìm kiếm"');
    expect(markup).not.toContain("Sony");
    expect(markup).not.toContain("Giá tối đa");
    expect(markup).toContain('role="note"');
    expect(markup).toContain("Bạn cần màu nào?");
    expect(markup).toContain('aria-label="So sánh sản phẩm"');
    expect(markup).toContain("Tai nghe A");
    expect(markup).toContain("Tai nghe B");
    expect(markup).toContain("950.000₫");
  });

  it.each([2900000, "2900000.00"])("formats card and comparison prices from %s", (price) => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;
    seam.messages = [{
      id: 1,
      role: "assistant",
      content: "Sản phẩm phù hợp.",
      products: [{ id: "phone-1", name: "Điện thoại", min_price: price, thumbnail_url: null }],
      comparison: [{ name: "Điện thoại", price }],
    }];

    const markup = renderWidget();

    expect(markup).toContain('<small>2.900.000₫</small>');
    expect(markup).toContain('<dd>2.900.000₫</dd>');
  });

  it("formats comparison attributes as readable Vietnamese pairs instead of raw JSON", () => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;
    seam.messages = [{
      id: 1,
      role: "assistant",
      content: "So sánh điện thoại.",
      comparison: [
        {
          id: "iphone-1",
          name: "iPhone 15",
          price: 21990000,
          attributes: { mau_sac: "Đen", phan_loai: "Điện thoại và phụ kiện" },
        },
        {
          id: "iphone-2",
          name: "iPhone 16",
          price: 24990000,
          attributes: { mau_sac: "Trắng", dung_luong: "256GB", empty: "   " },
        },
      ],
    }];

    const markup = renderWidget();

    expect(markup).toContain("<dt>Thuộc tính</dt>");
    expect(markup).toContain("<dd>Màu sắc: Đen · Phân loại: Điện thoại và phụ kiện</dd>");
    expect(markup).toContain("<dd>Màu sắc: Trắng · Dung lượng: 256GB</dd>");
    expect(markup).not.toContain("mau_sac");
    expect(markup).not.toContain("phan_loai");
  });

  it("formats empty objects, arrays, and nested objects cleanly in displayValue", () => {
    expect(displayValue("attributes", {})).toBe("—");
    expect(displayValue("attributes", { mau_sac: "   ", phan_loai: null })).toBe("—");
    expect(displayValue("attributes", ["Đen", "Trắng"])).toBe("Đen, Trắng");
    expect(displayValue("attributes", [])).toBe("—");
    expect(
      displayValue("selected_variant", {
        sku: "IP15-BLK",
        price: 21990000,
        attributes: { mau_sac: "Đen" },
      }),
    ).toBe("Mã SKU: IP15-BLK · Giá: 21.990.000₫ · Thuộc tính: Màu sắc: Đen");
  });

  it("renders backend-selected shop cards", () => {
    seam.auth = { user: { id: "customer-1" }, isAuthenticated: true };
    seam.isOpen = true;
    seam.messages = [{
      id: 1,
      role: "assistant",
      content: "Cửa hàng phù hợp.",
      products: [],
      shops: [{ id: "shop-1", name: "Samsung Store", slug: "samsung-store", status: "active" }],
    }];

    const markup = renderWidget();

    expect(markup).toContain('aria-label="Cửa hàng được gợi ý"');
    expect(markup).toContain("Samsung Store");
    expect(markup).toContain('href="/shops/shop-1"');
  });

  it("renders a login action for unauthenticated users and does not expose the composer", () => {
    seam.location = { pathname: "/products", search: "?q=headphones" };
    seam.isOpen = true;

    const markup = renderWidget();

    expect(markup).toContain("Đăng nhập để trò chuyện");
    expect(markup).toContain('aria-label="Đóng trợ lý mua sắm"');
    expect(markup).not.toContain('id="chat-message-input"');
    expect(markup).not.toContain('aria-label="Lịch sử trò chuyện"');
  });

  it("renders admin mode when user has ADMIN role and selects admin, plus HITL card and feedback", () => {
    seam.auth = { user: { id: "admin-1", roles: ["CUSTOMER", "ADMIN"] }, isAuthenticated: true };
    seam.location = { pathname: "/", search: "" };
    seam.selectedMode = "admin";
    seam.isOpen = true;
    seam.messages = [{
      id: 1,
      role: "assistant",
      content: "Tôi đề xuất thêm vào giỏ hàng.",
      traceId: "trace-123",
      pendingAction: {
        action_id: "11111111-1111-1111-1111-111111111111",
        action_type: "add_to_cart",
        title: "Thêm vào giỏ hàng",
        summary: "Thêm 1 sản phẩm vào giỏ hàng",
        payload: { variant_id: "22222222-2222-2222-2222-222222222222", quantity: 1 },
      },
      actionStatus: "pending",
    }];

    const markup = renderWidget();

    expect(markup).toContain('aria-label="Trợ lý quản trị"');
    expect(markup).toContain('aria-label="Chế độ trợ lý"');
    expect(markup).toContain("Quản trị");
    expect(markup).toContain("Thêm vào giỏ hàng");
    expect(markup).toContain("Xác nhận");
    expect(markup).toContain('aria-label="Hữu ích"');
    expect(markup).toContain('aria-label="Chưa hữu ích"');
  });

  it("keeps customer mode on /seller route without auto-switching and allows SELLER role switcher", () => {
    seam.auth = { user: { id: "seller-1", roles: ["CUSTOMER", "SELLER"] }, isAuthenticated: true };
    seam.location = { pathname: "/seller/orders", search: "" };
    seam.isOpen = true;
    seam.messages = [];

    // Default remains customer even on /seller/orders (no auto mode switch on navigation).
    const defaultMarkup = renderWidget();
    expect(defaultMarkup).toContain('aria-label="Trợ lý mua sắm"');
    expect(defaultMarkup).toContain('aria-label="Chế độ trợ lý"');
    expect(defaultMarkup).toContain("Người bán");

    // When user explicitly selects seller mode, seller assistant renders regardless of route.
    seam.selectedMode = "seller";
    seam.location = { pathname: "/products", search: "" };
    const sellerMarkup = renderWidget();
    expect(sellerMarkup).toContain('aria-label="Trợ lý người bán"');
    expect(sellerMarkup).toContain("Tổng quan doanh thu &amp; đơn hàng 30 ngày qua");
    expect(sellerMarkup).toContain("Kiểm tra sản phẩm sắp hết hàng");
    expect(sellerMarkup).toContain('aria-label="Đóng trợ lý người bán"');
  });

  it("never grants seller/admin mode to CUSTOMER-only users even if selectedMode is forged", () => {
    seam.auth = { user: { id: "customer-1", roles: ["CUSTOMER"] }, isAuthenticated: true };
    seam.location = { pathname: "/admin", search: "" };
    seam.selectedMode = "admin";
    seam.isOpen = true;

    const markup = renderWidget();
    expect(markup).toContain('aria-label="Trợ lý mua sắm"');
    expect(markup).not.toContain('aria-label="Chế độ trợ lý"');
  });
});
