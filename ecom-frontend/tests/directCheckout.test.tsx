import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { ApiError } from "../src/lib/api/errors";

const seam = vi.hoisted(() => ({
  slots: [] as any[],
  cursor: 0,
  effects: [] as Array<() => void>,
  navigate: vi.fn(),
  quoteDirect: vi.fn(),
  directCheckout: vi.fn(),
  listAddresses: vi.fn(),
  addAddress: vi.fn(),
}));

vi.mock("react", async (importOriginal) => ({
  ...(await importOriginal<typeof import("react")>()),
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
  useEffect(effect: () => any, deps: any[]) {
    const i = seam.cursor++;
    const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.();
      const state = { deps, cleanup: undefined as any };
      seam.slots[i] = state;
      seam.effects.push(() => {
        state.cleanup = effect();
      });
    }
  },
}));

vi.mock("react-router", () => ({ useNavigate: () => seam.navigate }));
vi.mock("../src/lib/api", () => ({
  ApiError,
  usersService: {
    listAddresses: (...args: any[]) => seam.listAddresses(...args),
    addAddress: (...args: any[]) => seam.addAddress(...args),
  },
  ordersService: {
    quoteDirectCheckout: (...args: any[]) => seam.quoteDirect(...args),
    directCheckout: (...args: any[]) => seam.directCheckout(...args),
  },
}));

import { useDirectCheckout } from "../src/features/product-detail/hooks/useDirectCheckout";
import { DirectCheckoutModal } from "../src/features/product-detail/components/DirectCheckoutModal";

const sampleQuote = (unitPrice = 250000, quantity = 2) => ({
  quote_token: "b".repeat(64),
  subtotal_amount: unitPrice * quantity,
  shipping_amount: 0,
  total_amount: unitPrice * quantity,
  shipping_policy: "FREE_SHIPPING",
  shops: [
    {
      shop_id: "shop-1",
      subtotal_amount: unitPrice * quantity,
      shipping_amount: 0,
      total_amount: unitPrice * quantity,
    },
  ],
  line: {
    variant_id: "var-1",
    quantity,
    unit_price: unitPrice,
    total_amount: unitPrice * quantity,
  },
});

const renderHook = (open = true, quantity = 2) => {
  seam.cursor = 0;
  const hook = useDirectCheckout({
    open,
    variantId: "var-1",
    quantity,
    maxStock: 5,
  });
  const effects = seam.effects.splice(0);
  effects.forEach((effect) => effect());
  return hook;
};

async function settle(open = true, quantity = 2) {
  let hook = renderHook(open, quantity);
  for (let i = 0; i < 8; i++) {
    await Promise.resolve();
    hook = renderHook(open, quantity);
  }
  return hook;
}

beforeEach(() => {
  seam.slots = [];
  seam.cursor = 0;
  seam.effects = [];
  seam.navigate.mockReset();
  seam.quoteDirect.mockReset();
  seam.directCheckout.mockReset();
  seam.listAddresses.mockReset();
  seam.addAddress.mockReset();
  seam.listAddresses.mockResolvedValue([
    {
      id: "addr-1",
      recipient_name: "Nguyễn An",
      recipient_phone: "0901234567",
      province: "TP.HCM",
      district: "Quận 1",
      ward: "Bến Nghé",
      address_line: "12 Lê Lợi",
      is_default: true,
    },
  ]);
  seam.quoteDirect.mockResolvedValue(sampleQuote());
  seam.directCheckout.mockResolvedValue({ id: "direct-order-1", total_amount: 500000 });
});

describe("useDirectCheckout — buy now directly from product page", () => {
  it("loads default address, fetches server quote, and submits direct COD order", async () => {
    const hook = await settle();
    expect(seam.quoteDirect).toHaveBeenCalledWith({
      address_id: "addr-1",
      payment_method: "COD",
      variant_id: "var-1",
      quantity: 2,
    });
    expect(hook.canSubmit).toBe(true);
    expect(hook.quote?.total_amount).toBe(500000);

    await hook.placeDirectOrder();
    expect(seam.directCheckout).toHaveBeenCalledWith(
      expect.objectContaining({
        address_id: "addr-1",
        payment_method: "COD",
        variant_id: "var-1",
        quantity: 2,
        expected_total: "500000.00",
        quote_token: "b".repeat(64),
        idempotency_key: expect.any(String),
      }),
    );
    expect(seam.navigate).toHaveBeenCalledWith("/orders/direct-order-1/success", {
      replace: true,
    });
  });

  it("replays identical idempotency payload on network error recovery", async () => {
    seam.directCheckout.mockRejectedValueOnce(new TypeError("network lost"));
    const hook = await settle();
    await hook.placeDirectOrder();
    const sent = seam.directCheckout.mock.calls[0][0];

    const recovering = renderHook();
    expect(recovering.recovering).toBe(true);
    expect(recovering.error).toContain("Kiểm tra lại đơn vừa gửi");

    await recovering.placeDirectOrder();
    expect(seam.directCheckout.mock.calls[1][0]).toEqual(sent);
    expect(seam.navigate).toHaveBeenCalledWith("/orders/direct-order-1/success", {
      replace: true,
    });
  });

  it("refreshes quote on 409 price conflict and requires explicit re-confirmation", async () => {
    seam.directCheckout.mockRejectedValueOnce(
      new ApiError(409, "Product prices changed or quote expired"),
    );
    seam.quoteDirect
      .mockResolvedValueOnce(sampleQuote(250000, 2))
      .mockResolvedValueOnce(sampleQuote(300000, 2));

    const hook = await settle();
    await hook.placeDirectOrder();
    const updated = await settle();
    expect(updated.error).toContain("Giá sản phẩm vừa thay đổi");
    expect(updated.quote?.total_amount).toBe(600000);
    expect(seam.directCheckout).toHaveBeenCalledOnce();

    await updated.placeDirectOrder();
    expect(seam.directCheckout).toHaveBeenLastCalledWith(
      expect.objectContaining({ expected_total: "600000.00" }),
    );
  });

  it("allows inline address creation and selects it immediately", async () => {
    seam.listAddresses.mockResolvedValue([]);
    seam.addAddress.mockResolvedValue({
      id: "addr-new",
      recipient_name: "Trần Bình",
      recipient_phone: "0988777666",
      province: "Hà Nội",
      district: "Cầu Giấy",
      ward: "Dịch Vọng",
      address_line: "88 Xuân Thủy",
      is_default: true,
    });

    const hook = await settle();
    expect(hook.addresses).toHaveLength(0);
    const created = await hook.createInlineAddress({
      recipient_name: "Trần Bình",
      recipient_phone: "0988777666",
      province: "Hà Nội",
      district: "Cầu Giấy",
      ward: "Dịch Vọng",
      address_line: "88 Xuân Thủy",
    });
    expect(created).toBe(true);
    const updated = await settle();
    expect(updated.addressId).toBe("addr-new");
    expect(seam.quoteDirect).toHaveBeenCalledWith(
      expect.objectContaining({ address_id: "addr-new" }),
    );
  });

  it("renders DirectCheckoutModal with product summary and cart-preservation note", () => {
    seam.cursor = 0;
    const html = renderToStaticMarkup(
      <DirectCheckoutModal
        open={true}
        onClose={vi.fn()}
        product={
          {
            id: "prod-1",
            name: "Tai nghe không dây Pro",
            image: "",
            price: 250000,
            category: "Âm thanh",
            brand: "NAOH",
            rating: 5,
            reviews: 12,
            createdAt: "",
            sellerId: "shop-1",
            slug: "tai-nghe",
            description: "",
            gallery: [],
            highlights: [],
            specifications: [],
            variants: [],
          } as never
        }
        variant={{ id: "var-1", label: "Đen · 256GB", priceDelta: 0, stock: 5 }}
        variantLabel="Đen · 256GB"
        unitPrice={250000}
        quantity={2}
        onQuantityChange={vi.fn()}
      />,
    );
    expect(html).toContain("Mua ngay không cần vào giỏ hàng");
    expect(html).toContain("Tai nghe không dây Pro");
    expect(html).toContain("Đen · 256GB");
    expect(html).toContain("Giỏ hàng hiện tại của bạn được giữ nguyên");
    expect(html).toContain("Đặt hàng COD ngay");
  });
});
