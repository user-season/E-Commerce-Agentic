import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

const seam = vi.hoisted(() => ({
  navigate: vi.fn(),
  location: { pathname: "/", search: "" },
  auth: {
    isAuthenticated: false,
    isAdmin: false,
    isSeller: false,
    isCustomer: false,
    user: null,
    logout: vi.fn(),
  },
  shop: {
    cartCount: 0,
    wishlist: [],
    toast: null,
    notify: vi.fn(),
    dismissToast: vi.fn(),
  },
  market: { categories: [], setSearchHistory: vi.fn() },
}));

vi.mock("react-router", async (importOriginal) => ({
  ...await importOriginal<typeof import("react-router")>(),
  Outlet: () => null,
  useNavigate: () => seam.navigate,
  useLocation: () => seam.location,
}));
vi.mock("../src/components/layout/Header", () => ({
  Header: ({ onWishlist }: { onWishlist: () => void }) => {
    onWishlist();
    return null;
  },
}));
vi.mock("../src/components/layout/Footer", () => ({ Footer: () => null }));
vi.mock("../src/components/layout/CartDrawer", () => ({ CartDrawer: () => null }));
vi.mock("../src/components/chat/ChatWidget", () => ({ ChatWidget: () => null }));
vi.mock("../src/components/ui/ToastViewport", () => ({ ToastViewport: () => null }));
vi.mock("../src/app/providers/ShopProvider", () => ({ useShop: () => seam.shop }));
vi.mock("../src/app/providers/AuthProvider", () => ({ useAuth: () => seam.auth }));
vi.mock("../src/app/providers/MarketplaceProvider", () => ({ useMarketplace: () => seam.market }));

import { StorefrontLayout } from "../src/app/layouts/StorefrontLayout";

beforeEach(() => {
  seam.navigate.mockReset();
});

describe("StorefrontLayout wishlist navigation", () => {
  it("opens the customer wishlist instead of the product listing", () => {
    renderToStaticMarkup(<StorefrontLayout />);

    expect(seam.navigate).toHaveBeenCalledWith("/account/wishlist");
    expect(seam.navigate).not.toHaveBeenCalledWith("/products?wishlist=1");
  });
});
