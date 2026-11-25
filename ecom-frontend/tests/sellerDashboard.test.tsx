import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

const seam = vi.hoisted(() => ({
  slots: [] as any[],
  cursor: 0,
  effects: [] as Array<() => void>,
  getMyShops: vi.fn(),
  getShopAnalytics: vi.fn(),
  getShopLowStock: vi.fn(),
  getShopOrders: vi.fn(),
  advanceShopOrder: vi.fn(),
  adjustSellerStock: vi.fn(),
}));

vi.mock("react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react")>();
  return {
    ...actual,
    useState(initial: any) {
      const i = seam.cursor++;
      if (!(i in seam.slots)) {
        seam.slots[i] = typeof initial === "function" ? initial() : initial;
      }
      return [
        seam.slots[i],
        (next: any) => {
          seam.slots[i] = typeof next === "function" ? next(seam.slots[i]) : next;
        },
      ];
    },
    useRef(initial: any) {
      const i = seam.cursor++;
      if (!(i in seam.slots)) seam.slots[i] = { current: initial };
      return seam.slots[i];
    },
    useCallback(fn: any) {
      return fn;
    },
    useMemo(factory: () => any) {
      return factory();
    },
    useEffect(effect: () => any, deps: any[]) {
      const i = seam.cursor++;
      const previous = seam.slots[i];
      if (!previous || !deps || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
        previous?.cleanup?.();
        const state = { deps, cleanup: undefined as any };
        seam.slots[i] = state;
        seam.effects.push(() => {
          state.cleanup = effect();
        });
      }
    },
  };
});

vi.mock("react-router", () => ({
  Link: ({ to, children, ...props }: { to: string; children: unknown }) => (
    <a href={to} {...props}>
      {children as never}
    </a>
  ),
}));

vi.mock("../src/lib/api", () => ({
  ApiError: class ApiError extends Error {
    status: number;
    constructor(message: string, status = 500) {
      super(message);
      this.status = status;
    }
  },
  sellerService: {
    getMyShops: (...args: any[]) => seam.getMyShops(...args),
    getShopAnalytics: (...args: any[]) => seam.getShopAnalytics(...args),
    getShopLowStock: (...args: any[]) => seam.getShopLowStock(...args),
    getShopOrders: (...args: any[]) => seam.getShopOrders(...args),
    advanceShopOrder: (...args: any[]) => seam.advanceShopOrder(...args),
  },
}));

vi.mock("../src/lib/api/services/sellerProductsService", () => ({
  adjustSellerStock: (...args: any[]) => seam.adjustSellerStock(...args),
}));

import {
  DEFAULT_RESTOCK_REASON,
  useSellerDashboard,
} from "../src/features/seller-dashboard/hooks/useSellerDashboard";
import { SellerActionPanels } from "../src/features/seller-dashboard/components/SellerActionPanels";
import { SellerInsightsPanels } from "../src/features/seller-dashboard/components/SellerInsightsPanels";
import { SellerRevenueChart } from "../src/features/seller-dashboard/components/SellerRevenueChart";

const MOCK_SHOPS = [
  {
    id: "shop-1",
    owner_id: "owner-1",
    name: "NAOH Studio",
    slug: "naoh-studio",
    description: "Âm thanh cao cấp",
    is_on_vacation: false,
    status: "active",
  },
  {
    id: "shop-2",
    owner_id: "owner-1",
    name: "NAOH Accessories",
    slug: "naoh-accessories",
    description: "Phụ kiện công nghệ",
    is_on_vacation: true,
    status: "active",
  },
];

const MOCK_ANALYTICS = {
  shop_id: "shop-1",
  shop_name: "NAOH Studio",
  status: "active",
  is_on_vacation: false,
  period_days: 30,
  revenue_delivered: 1000000,
  revenue_in_progress: 550000,
  previous_revenue_delivered: 500000,
  revenue_growth_pct: 100.0,
  total_orders: 3,
  previous_total_orders: 2,
  orders_growth_pct: 50.0,
  average_order_value: 1000000,
  orders_by_status: {
    PENDING: 1,
    CONFIRMED: 0,
    PROCESSING: 0,
    SHIPPED: 0,
    DELIVERED: 1,
    CANCELLED: 1,
  },
  cancellation_rate: 0.3333,
  products_by_status: {
    draft: 1,
    pending: 0,
    approved: 2,
    rejected: 1,
  },
  low_stock_variant_count: 1,
  average_rating: 4.5,
  review_count: 8,
  top_products: [
    {
      product_id: "prod-1",
      product_name: "Tai nghe Pro",
      units_sold: 2,
      revenue: 1000000,
    },
  ],
  lowest_rated_products: [
    {
      product_id: "prod-2",
      product_name: "Cáp sạc nhanh",
      average_rating: 3.2,
      review_count: 5,
    },
  ],
  daily_series: [
    {
      date: "2026-11-24",
      revenue_delivered: 0,
      revenue_in_progress: 550000,
      total_orders: 1,
      delivered_orders: 0,
      cancelled_orders: 0,
    },
    {
      date: "2026-11-25",
      revenue_delivered: 1000000,
      revenue_in_progress: 0,
      total_orders: 2,
      delivered_orders: 1,
      cancelled_orders: 1,
    },
  ],
};

const MOCK_LOW_STOCK = [
  {
    product_id: "prod-1",
    product_name: "Tai nghe Pro",
    product_status: "approved",
    variant_id: "var-1",
    sku: "TN-LOW",
    attributes: { Màu: "Đen" },
    price: 500000,
    quantity_on_hand: 4,
    quantity_reserved: 2,
    available_quantity: 2,
  },
];

const MOCK_PENDING_ORDERS = {
  items: [
    {
      id: "part-1",
      order_id: "order-1",
      shop_id: "shop-1",
      status: "PENDING",
      subtotal_amount: 550000,
      order_number: "ORD-PEN-002",
      customer_name: "Nguyễn Văn A",
      customer_email: "a@example.com",
      shipping_address: {},
      items: [
        {
          id: "item-1",
          product_id: "prod-1",
          product_name: "Tai nghe Pro",
          sku_snapshot: "TN-HIGH",
          attributes_snapshot: {},
          unit_price: 550000,
          quantity: 1,
          total_amount: 550000,
        },
      ],
    },
  ],
  page: 1,
  page_size: 5,
  total: 1,
  total_pages: 1,
};

function runHook() {
  seam.cursor = 0;
  const result = useSellerDashboard();
  seam.effects.splice(0).forEach((effect) => effect());
  return result;
}

async function settleHook() {
  let state = runHook();
  for (let i = 0; i < 8; i++) {
    await Promise.resolve();
    state = runHook();
  }
  return state;
}

beforeEach(() => {
  seam.slots = [];
  seam.cursor = 0;
  seam.effects = [];
  seam.getMyShops.mockReset().mockResolvedValue(MOCK_SHOPS);
  seam.getShopAnalytics.mockReset().mockResolvedValue(MOCK_ANALYTICS);
  seam.getShopLowStock.mockReset().mockResolvedValue(MOCK_LOW_STOCK);
  seam.getShopOrders.mockReset().mockResolvedValue(MOCK_PENDING_ORDERS);
  seam.advanceShopOrder.mockReset().mockResolvedValue({ id: "part-1", status: "CONFIRMED" });
  seam.adjustSellerStock.mockReset().mockResolvedValue({
    variant_id: "var-1",
    quantity_on_hand: 14,
    quantity_reserved: 2,
  });
});

describe("useSellerDashboard hook", () => {
  it("loads shops, analytics, low-stock, and pending orders in parallel and supports switching shop and days", async () => {
    let state = await settleHook();

    expect(state.shops).toHaveLength(2);
    expect(state.selectedShopId).toBe("shop-1");
    expect(state.analytics?.shop_name).toBe("NAOH Studio");
    expect(state.lowStock).toHaveLength(1);
    expect(state.pendingOrders).toHaveLength(1);
    expect(seam.getShopAnalytics).toHaveBeenCalledWith("shop-1", 30, 5);
    expect(seam.getShopOrders).toHaveBeenCalledWith("shop-1", 1, 5, "PENDING");

    // Switch day window to 7 days and shop to shop-2.
    state.setDays(7);
    state.setSelectedShopId("shop-2");
    state = await settleHook();

    expect(seam.getShopAnalytics).toHaveBeenLastCalledWith("shop-2", 7, 5);
    expect(seam.getShopLowStock).toHaveBeenLastCalledWith("shop-2", 5, 8);
    expect(seam.getShopOrders).toHaveBeenLastCalledWith("shop-2", 1, 5, "PENDING");
  });

  it("isolates partial API failure without breaking analytics or pending orders", async () => {
    seam.getShopLowStock.mockRejectedValueOnce(new Error("Inventory timeout"));

    const state = await settleHook();

    expect(state.analytics?.total_orders).toBe(3);
    expect(state.pendingOrders).toHaveLength(1);
    expect(state.lowStock).toEqual([]);
    expect(state.lowStockError).toContain("Inventory timeout");
    expect(state.analyticsError).toBeNull();
  });

  it("executes quick confirm order and quick restock actions and refreshes dashboard", async () => {
    let state = await settleHook();
    seam.getShopAnalytics.mockClear();

    await state.confirmOrder("part-1", "ORD-PEN-002");
    state = await settleHook();
    expect(seam.advanceShopOrder).toHaveBeenCalledWith("part-1");
    expect(state.feedback).toEqual({
      kind: "success",
      text: "Đã xác nhận đơn hàng ORD-PEN-002.",
    });
    expect(seam.getShopAnalytics).toHaveBeenCalledTimes(1);

    await state.restockVariant("var-1", "TN-LOW", 10);
    state = await settleHook();
    expect(seam.adjustSellerStock).toHaveBeenCalledWith("var-1", 10, DEFAULT_RESTOCK_REASON);
    expect(state.feedback).toEqual({
      kind: "success",
      text: "Đã nhập thêm +10 sản phẩm cho SKU TN-LOW.",
    });

    // Rejects invalid non-positive delta without calling API.
    seam.adjustSellerStock.mockClear();
    await state.restockVariant("var-1", "TN-LOW", 0);
    state = runHook();
    expect(seam.adjustSellerStock).not.toHaveBeenCalled();
    expect(state.feedback?.kind).toBe("error");
  });
});

describe("Seller Dashboard presentation components", () => {
  it("renders revenue SVG chart, action panels with quick actions, and insights panels", () => {
    const chartHtml = renderToStaticMarkup(
      <SellerRevenueChart series={MOCK_ANALYTICS.daily_series} days={30} />,
    );
    expect(chartHtml).toContain("Xu hướng kinh doanh (30 ngày gần nhất)");
    expect(chartHtml).toContain("<svg");
    expect(chartHtml).toContain("Doanh thu đã giao");

    const actionsHtml = renderToStaticMarkup(
      <SellerActionPanels
        shopActive={true}
        pendingOrders={MOCK_PENDING_ORDERS.items}
        pendingOrdersTotal={1}
        pendingOrdersError={null}
        lowStock={MOCK_LOW_STOCK}
        lowStockError={null}
        loading={false}
        workingOrderId={null}
        workingVariantId={null}
        onConfirmOrder={async () => {}}
        onRestockVariant={async () => {}}
      />,
    );
    expect(actionsHtml).toContain("ORD-PEN-002");
    expect(actionsHtml).toContain("Xác nhận đơn");
    expect(actionsHtml).toContain("TN-LOW");
    expect(actionsHtml).toContain("Nhập kho");

    const insightsHtml = renderToStaticMarkup(
      <SellerInsightsPanels analytics={MOCK_ANALYTICS} />,
    );
    expect(insightsHtml).toContain("Phễu xử lý đơn hàng");
    expect(insightsHtml).toContain("1 sản phẩm bị từ chối");
    expect(insightsHtml).toContain("Tai nghe Pro");
    expect(insightsHtml).toContain("Cáp sạc nhanh");
  });
});
