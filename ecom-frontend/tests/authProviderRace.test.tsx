import { afterEach, describe, expect, it, vi } from "vitest";
import { authService } from "../src/lib/api";
import { tokenStore } from "../src/lib/api/tokenStore";

const user = {
  id: "user-1",
  email: "race@example.test",
  full_name: "Race User",
  status: "active",
  roles: ["CUSTOMER"],
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function jsonResponse(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function emptyResponse(status = 204) {
  return new Response(null, { status });
}

afterEach(() => {
  tokenStore.clear();
  vi.unstubAllGlobals();
});

describe("authentication operation ordering", () => {
  it("does not install a late login token after logout", async () => {
    const loginResponse = deferred<Response>();
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/login")) return loginResponse.promise;
      if (url.endsWith("/auth/logout")) return Promise.resolve(emptyResponse());
      return Promise.resolve(jsonResponse(user));
    });
    vi.stubGlobal("fetch", fetchMock);
    const login = authService.login({ email: user.email, password: "password" });

    await authService.logout();
    loginResponse.resolve(jsonResponse({ access_token: "late-token", token_type: "bearer" }));

    await expect(login).rejects.toThrow();
    expect(tokenStore.get()).toBeNull();
    expect(fetchMock.mock.calls.map(([input]) => String(input))).not.toContainEqual(
      expect.stringContaining("/auth/me"),
    );
  });

  it("does not install a late refresh token after logout", async () => {
    const refreshResponse = deferred<Response>();
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) return refreshResponse.promise;
      if (url.endsWith("/auth/logout")) return Promise.resolve(emptyResponse());
      return Promise.resolve(jsonResponse(user));
    });
    vi.stubGlobal("fetch", fetchMock);
    const restore = authService.restoreSession();

    await authService.logout();
    refreshResponse.resolve(jsonResponse({ access_token: "late-refresh", token_type: "bearer" }));

    await expect(restore).rejects.toThrow();
    expect(tokenStore.get()).toBeNull();
    expect(fetchMock.mock.calls.map(([input]) => String(input))).not.toContainEqual(
      expect.stringContaining("/auth/me"),
    );
  });

  it("rejects a late current-user response after logout", async () => {
    const currentUserResponse = deferred<Response>();
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return Promise.resolve(jsonResponse({ access_token: "restored-token", token_type: "bearer" }));
      }
      if (url.endsWith("/auth/me")) return currentUserResponse.promise;
      if (url.endsWith("/auth/logout")) return Promise.resolve(emptyResponse());
      return Promise.resolve(jsonResponse(user));
    });
    vi.stubGlobal("fetch", fetchMock);
    const restore = authService.restoreSession();
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    await authService.logout();
    currentUserResponse.resolve(jsonResponse(user));

    await expect(restore).rejects.toThrow();
    expect(tokenStore.get()).toBeNull();
  });
});
