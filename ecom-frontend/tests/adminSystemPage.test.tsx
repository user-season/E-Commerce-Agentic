import { afterEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { AdminSystemPage } from "../src/pages/admin/AdminOperationsPages";

const seam = vi.hoisted(() => ({
  stateIndex: 0,
  probes: [
    { id: "backend", label: "FastAPI Backend REST API", status: "active", latency_ms: 12.5 },
    { id: "recommendation_worker", label: "Recommendation Worker", status: "unknown" },
  ],
  getSystemHealth: vi.fn(),
}));
vi.mock("react", async (importOriginal) => ({
  ...await importOriginal<typeof import("react")>(),
  useState: (initial: unknown) => {
    const value = seam.stateIndex++ === 0 ? seam.probes : initial;
    return [value, vi.fn()];
  },
  useEffect: vi.fn(),
}));
vi.mock("../src/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../src/lib/api")>()),
  adminService: { getSystemHealth: seam.getSystemHealth },
}));
const getSystemHealth = seam.getSystemHealth;

describe("AdminSystemPage", () => {
  afterEach(() => {
    getSystemHealth.mockReset();
    seam.stateIndex = 0;
  });

  it("renders service statuses and latency from the health response", () => {
    seam.stateIndex = 0;
    const html = renderToStaticMarkup(<AdminSystemPage />);

    expect(html).toContain("FastAPI Backend REST API");
    expect(html).toContain("Hoạt động");
    expect(html).toContain("Recommendation Worker");
    expect(html).toContain("Chưa xác định");
    expect(html).toContain("12.5 ms");
  });
});
