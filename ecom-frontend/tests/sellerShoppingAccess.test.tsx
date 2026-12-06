import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

const authMock = vi.hoisted(() => ({
  isAuthenticated: true,
  status: "authenticated" as "idle" | "loading" | "authenticated" | "unauthenticated",
  isAdmin: false,
  isSeller: true,
  isCustomer: false,
}));

const navigateCalls = vi.hoisted(() => [] as string[]);

vi.mock("react-router", async (importOriginal) => ({
  ...(await importOriginal<typeof import("react-router")>()),
  useLocation: () => ({ pathname: "/checkout", search: "" }),
  Navigate: ({ to }: { to: string }) => {
    navigateCalls.push(to);
    return null;
  },
}));

vi.mock("../src/app/providers/AuthProvider", () => ({
  useAuth: () => authMock,
}));

import { RequireCustomerAuth } from "../src/app/router/RequireCustomerAuth";

beforeEach(() => {
  navigateCalls.length = 0;
  authMock.isAuthenticated = true;
  authMock.status = "authenticated";
  authMock.isAdmin = false;
  authMock.isSeller = true;
  authMock.isCustomer = false;
});

describe("RequireCustomerAuth", () => {
  it("allows authenticated sellers to access customer shopping and account routes", () => {
    const html = renderToStaticMarkup(
      <RequireCustomerAuth>
        <div>Checkout Page</div>
      </RequireCustomerAuth>,
    );

    expect(html).toContain("Checkout Page");
    expect(navigateCalls).toEqual([]);
  });

  it("still redirects admins to /admin", () => {
    authMock.isAdmin = true;
    authMock.isSeller = false;

    const html = renderToStaticMarkup(
      <RequireCustomerAuth>
        <div>Checkout Page</div>
      </RequireCustomerAuth>,
    );

    expect(html).toBe("");
    expect(navigateCalls).toEqual(["/admin"]);
  });

  it("redirects unauthenticated users to /auth/login", () => {
    authMock.isAuthenticated = false;
    authMock.status = "unauthenticated";
    authMock.isSeller = false;

    const html = renderToStaticMarkup(
      <RequireCustomerAuth>
        <div>Checkout Page</div>
      </RequireCustomerAuth>,
    );

    expect(html).toBe("");
    expect(navigateCalls).toEqual(["/auth/login"]);
  });
});
