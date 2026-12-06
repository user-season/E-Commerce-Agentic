import { Link } from "react-router";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type {
  ChatMode,
  ChatProduct,
  ChatShop,
  PageContext,
  PendingAction,
} from "../../lib/api/services/chatService";
import { formatAttributeKey } from "../../features/product-detail/utils/formatAttributes";

export type ActionStatus = "pending" | "executing" | "done" | "cancelled" | "error";

export type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  traceId?: string | null;
  products?: ChatProduct[];
  shops?: ChatShop[];
  appliedFilters?: Record<string, unknown>;
  clarification?: string | null;
  comparison?: Array<Record<string, unknown>>;
  pendingAction?: PendingAction | null;
  actionStatus?: ActionStatus;
  actionMessage?: string;
  feedback?: "up" | "down" | null;
};

export const MAX_MESSAGE_LENGTH = 4000;

const CUSTOMER_QUICK_PROMPTS = [
  "Sản phẩm bán chạy nhất",
  "Kiểm tra giỏ hàng của tôi",
  "Đơn hàng gần nhất của tôi",
  "Chính sách đổi trả",
];

const SELLER_QUICK_PROMPTS = [
  "Tổng quan doanh thu & đơn hàng 30 ngày qua",
  "Kiểm tra sản phẩm sắp hết hàng",
  "Đơn hàng đang chờ xác nhận của shop",
  "Sản phẩm nào đang bị từ chối hoặc chờ duyệt?",
];

const ADMIN_QUICK_PROMPTS = [
  "Tổng quan vận hành hệ thống hôm nay",
  "Kiểm tra sức khỏe các dịch vụ (DB, Redis, Agent, Rec)",
  "Thống kê chất lượng trợ lý AI 7 ngày qua",
  "Danh sách sản phẩm đang chờ kiểm duyệt",
];

export const MODE_SHORT_LABELS: Record<ChatMode, string> = {
  customer: "Mua sắm",
  seller: "Người bán",
  admin: "Quản trị",
};

export function getAllowedChatModes(
  isAuthenticated: boolean,
  roles?: string[] | null,
): ChatMode[] {
  if (!isAuthenticated) return [];
  const normalized = new Set((roles ?? []).map((r) => r.toUpperCase()));
  const modes: ChatMode[] = ["customer"];
  if (normalized.has("SELLER")) modes.push("seller");
  if (normalized.has("ADMIN")) modes.push("admin");
  return modes;
}

export function resolveActiveChatMode(
  selectedMode: ChatMode | null,
  allowedModes: ChatMode[],
): ChatMode {
  if (selectedMode && allowedModes.includes(selectedMode)) {
    return selectedMode;
  }
  return allowedModes[0] ?? "customer";
}

const UUID_PATTERN = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";
const PRODUCT_RE = new RegExp(`^/products/(${UUID_PATTERN})`);
const SHOP_RE = new RegExp(`^/shops/(${UUID_PATTERN})`);
const ORDER_RE = new RegExp(`^/(?:account|seller)/orders/(${UUID_PATTERN})`);

export function extractPageContext(pathname: string): PageContext {
  const productMatch = PRODUCT_RE.exec(pathname);
  const shopMatch = SHOP_RE.exec(pathname);
  const orderMatch = ORDER_RE.exec(pathname);
  return {
    pathname: pathname || "/",
    ...(productMatch ? { product_id: productMatch[1] } : {}),
    ...(shopMatch ? { shop_id: shopMatch[1] } : {}),
    ...(orderMatch ? { order_id: orderMatch[1] } : {}),
  };
}

export function getModeMeta(mode: ChatMode) {
  switch (mode) {
    case "seller":
      return {
        title: "Trợ lý người bán",
        subtitle: "Hỗ trợ đơn hàng, tồn kho, doanh thu & hộp thư",
        welcome: "Xin chào! Tôi có thể hỗ trợ gì cho gian hàng của bạn?",
        quickPrompts: SELLER_QUICK_PROMPTS,
      };
    case "admin":
      return {
        title: "Trợ lý quản trị",
        subtitle: "Giám sát vận hành, kiểm duyệt & hiệu năng AI",
        welcome: "Xin chào quản trị viên! Bạn cần kiểm tra chỉ số nào?",
        quickPrompts: ADMIN_QUICK_PROMPTS,
      };
    default:
      return {
        title: "Trợ lý mua sắm",
        subtitle: "Hỗ trợ tìm sản phẩm, đơn hàng & chính sách",
        welcome: "Xin chào! Bạn đang tìm sản phẩm nào?",
        quickPrompts: CUSTOMER_QUICK_PROMPTS,
      };
  }
}

const filterLabels: Record<string, string> = {
  search: "Từ khóa",
  category_id: "Danh mục",
  min_price: "Giá từ",
  max_price: "Giá tối đa",
  min_rating: "Đánh giá tối thiểu",
  min_sold: "Lượt bán tối thiểu",
  brand: "Thương hiệu",
  sort: "Sắp xếp",
  page: "Trang",
  page_size: "Số sản phẩm mỗi trang",
  name: "Sản phẩm",
  price: "Giá",
  average_rating: "Đánh giá trung bình",
  review_count: "Số lượt đánh giá",
  sold_count: "Đã bán",
  selected_variant: "Phiên bản",
  attributes: "Thuộc tính",
  in_stock: "Tình trạng hàng",
  available_quantity: "Số lượng còn lại",
  sku: "Mã SKU",
};

function formatObjectValue(record: Record<string, unknown>): string {
  const parts = Object.entries(record)
    .map(([entryKey, entryValue]) => {
      if (entryValue == null) return null;
      const formatted = displayValue(entryKey, entryValue).trim();
      if (!formatted || formatted === "—") return null;
      const label = entryKey in filterLabels ? displayLabel(entryKey) : formatAttributeKey(entryKey);
      return `${label}: ${formatted}`;
    })
    .filter((entry): entry is string => entry !== null);
  return parts.length > 0 ? parts.join(" · ") : "—";
}

export function displayValue(key: string, value: unknown): string {
  if (value == null) return "—";
  if (typeof value === "boolean") {
    return key === "in_stock" ? (value ? "Còn hàng" : "Hết hàng") : value ? "Có" : "Không";
  }
  if (/price/i.test(key) && (typeof value === "number" || typeof value === "string")) {
    const price = Number(value);
    if (value !== "" && Number.isFinite(price)) {
      return `${price.toLocaleString("vi-VN", { maximumFractionDigits: 0 })}₫`;
    }
  }
  if (Array.isArray(value)) {
    const items = value
      .map((item) => displayValue(key, item).trim())
      .filter((item) => item !== "" && item !== "—");
    return items.length > 0 ? items.join(", ") : "—";
  }
  if (typeof value === "object") {
    return formatObjectValue(value as Record<string, unknown>);
  }
  return String(value);
}

export function displayLabel(key: string): string {
  return filterLabels[key] ?? key.replaceAll("_", " ");
}

export function productHeading(product: Record<string, unknown>, index: number): string {
  return typeof product.name === "string" ? product.name : `Sản phẩm ${index + 1}`;
}

export function AssistantMarkdown({ content }: { content: string }) {
  return (
    <Markdown
      remarkPlugins={[remarkGfm]}
      components={{
        a: ({ node, href, children, ...props }) =>
          href?.startsWith("/") && !href.startsWith("//") ? (
            <Link to={href} {...props}>{children}</Link>
          ) : (
            <a href={href} {...props}>{children}</a>
          ),
        table: ({ node, ...props }) => (
          <div
            className="chat-markdown-table-wrapper"
            role="region"
            aria-label="Bảng, có thể cuộn ngang"
            tabIndex={0}
          >
            <table {...props} />
          </div>
        ),
      }}
    >
      {content}
    </Markdown>
  );
}
