import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router";

const seam = vi.hoisted(() => ({
  toast: "",
  logout: vi.fn(),
  dismissToast: vi.fn(),
}));

vi.mock("../src/app/providers/AuthProvider", () => ({
  useAuth: () => ({
    isAuthenticated: true,
    user: {
      id: "admin-1",
      name: "Admin NAOH",
      email: "admin@naoh.shop",
      status: "active",
      roles: ["ADMIN"],
    },
    logout: seam.logout,
  }),
}));

vi.mock("../src/app/providers/ShopProvider", () => ({
  useShop: () => ({
    toast: seam.toast,
    dismissToast: seam.dismissToast,
  }),
}));

import { AdminLayout } from "../src/features/admin/components/AdminLayout";
import { AdminStatusBadge, initials, shortUuid } from "../src/features/admin/components/AdminUi";

describe("AdminLayout and AdminUi", () => {
  it("renders grouped navigation, admin profile, breadcrumb, and outlet content", () => {
    seam.toast = "";
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={["/admin/moderation"]}>
        <Routes>
          <Route path="/admin" element={<AdminLayout />}>
            <Route path="moderation" element={<div>Moderation Body</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );

    expect(html).toContain("Admin Console");
    expect(html).toContain("Vận hành &amp; Kiểm duyệt");
    expect(html).toContain("AI &amp; Recommendation");
    expect(html).toContain("Hệ thống &amp; Bảo mật");
    expect(html).toContain("Admin NAOH");
    expect(html).toContain("admin@naoh.shop");
    expect(html).toContain("Kiểm duyệt sản phẩm");
    expect(html).toContain("Moderation Body");
    expect(html).toContain("Mở trợ lý quản trị");
  });

  it("renders active admin toast notifications inside the admin shell", () => {
    seam.toast = "Đã phê duyệt sản phẩm thành công";
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={["/admin"]}>
        <Routes>
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<div>Overview</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );

    expect(html).toContain("Đã phê duyệt sản phẩm thành công");
    expect(html).toContain('role="status"');
  });

  it("maps status badges and formats initials and UUIDs cleanly", () => {
    expect(renderToStaticMarkup(<AdminStatusBadge status="active" />)).toContain("Hoạt động");
    expect(renderToStaticMarkup(<AdminStatusBadge status="suspended" />)).toContain("Đã khóa");
    expect(renderToStaticMarkup(<AdminStatusBadge status="DELIVERED" />)).toContain("Đã giao");
    expect(initials("Nguyen Van An")).toBe("NA");
    expect(shortUuid("12345678-90ab-cdef-1234-567890abcdef")).toBe("12345678…cdef");
  });
});
