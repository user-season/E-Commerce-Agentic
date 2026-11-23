import { afterEach, describe, expect, it, vi } from "vitest";
import { request } from "../src/lib/api/client";
import { authService } from "../src/lib/api";
import { tokenStore } from "../src/lib/api/tokenStore";

const user = {
  id: "user-1",
  email: "session@example.com",
  full_name: "Session User",
  status: "active",
  roles: ["CUSTOMER"],
};

function jsonResponse(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

afterEach(() => {
  tokenStore.clear();
  vi.unstubAllGlobals();
});

describe("persistent authentication session", () => {
  it("restores the session by refreshing then loading the current user", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ access_token: "restored-token", token_type: "bearer" }))
      .mockResolvedValueOnce(jsonResponse(user));
    vi.stubGlobal("fetch", fetchMock);

    const restored = await authService.restoreSession();

    expect(restored).toEqual(user);
    expect(tokenStore.get()).toBe("restored-token");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining("/auth/refresh"),
      expect.objectContaining({ credentials: "include" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      expect.stringContaining("/auth/me"),
      expect.objectContaining({
        credentials: "include",
        headers: expect.objectContaining({ Authorization: "Bearer restored-token" }),
      }),
    );
  });

  it("shares one refresh between concurrent session restores", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(String(input).endsWith("/auth/refresh")
        ? jsonResponse({ access_token: "restored-token", token_type: "bearer" })
        : jsonResponse(user)),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(Promise.all([
      authService.restoreSession(),
      authService.restoreSession(),
    ])).resolves.toEqual([user, user]);

    expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/refresh"))).toHaveLength(1);
    expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/me"))).toHaveLength(2);
  });

  it("does not reuse an old session refresh token after a new login", async () => {
    const oldRefreshResponse = deferred<Response>();
    let refreshCalls = 0;
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const authorization = new Headers(init?.headers).get("Authorization");
      if (url.endsWith("/auth/refresh")) {
        refreshCalls += 1;
        return refreshCalls === 1
          ? oldRefreshResponse.promise
          : Promise.resolve(jsonResponse({ access_token: "user-b-fresh", token_type: "bearer" }));
      }
      if (url.endsWith("/protected")) {
        if (authorization === "Bearer user-a-fresh") {
          return Promise.resolve(jsonResponse({ account: "user-a" }));
        }
        if (authorization === "Bearer user-b-fresh") {
          return Promise.resolve(jsonResponse({ account: "user-b" }));
        }
        return Promise.resolve(jsonResponse({ detail: "expired" }, 401));
      }
      return Promise.resolve(jsonResponse({ ok: true }));
    });
    vi.stubGlobal("fetch", fetchMock);

    const generationA = tokenStore.beginAuthOperation();
    tokenStore.set("user-a-expired", generationA);
    const requestA = request("GET", "/protected");
    await vi.waitFor(() => expect(refreshCalls).toBe(1));

    const generationB = tokenStore.beginAuthOperation();
    tokenStore.set("user-b-expired", generationB);
    const requestB = request("GET", "/protected");
    await vi.waitFor(() => expect(refreshCalls).toBe(2));
    oldRefreshResponse.resolve(jsonResponse({ access_token: "user-a-fresh", token_type: "bearer" }));

    await expect(requestA).rejects.toThrow("superseded");
    await expect(requestB).resolves.toEqual({ account: "user-b" });
    expect(refreshCalls).toBe(2);
  });

  it("refreshes once after an API 401 and retries with the new access token", async () => {
    tokenStore.set("expired-token");
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "expired" }, 401))
      .mockResolvedValueOnce(jsonResponse({ access_token: "fresh-token", token_type: "bearer" }))
      .mockResolvedValueOnce(jsonResponse({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(request("GET", "/protected")).resolves.toEqual({ ok: true });

    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1][0]).toContain("/auth/refresh");
    expect(fetchMock.mock.calls[2][1].headers).toMatchObject({
      Authorization: "Bearer fresh-token",
    });
  });

  it("does not rotate again when a concurrent 401 arrives after refresh completed", async () => {
    tokenStore.set("expired-token");
    let releaseSecondResponse!: (response: Response) => void;
    const secondResponse = new Promise<Response>((resolve) => {
      releaseSecondResponse = resolve;
    });
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const authorization = new Headers(init?.headers).get("Authorization");
      if (url.endsWith("/first")) {
        return Promise.resolve(authorization === "Bearer expired-token"
          ? jsonResponse({ detail: "expired" }, 401)
          : jsonResponse({ ok: true }));
      }
      if (url.endsWith("/second")) {
        return authorization === "Bearer expired-token"
          ? secondResponse
          : Promise.resolve(jsonResponse({ ok: true }));
      }
      if (url.endsWith("/auth/refresh")) {
        return Promise.resolve(jsonResponse({ access_token: "fresh-token", token_type: "bearer" }));
      }
      return Promise.resolve(jsonResponse({ ok: true }));
    });
    vi.stubGlobal("fetch", fetchMock);

    const secondRequest = request("GET", "/second");
    await expect(request("GET", "/first")).resolves.toEqual({ ok: true });
    releaseSecondResponse(jsonResponse({ detail: "expired" }, 401));
    await expect(secondRequest).resolves.toEqual({ ok: true });

    expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/refresh"))).toHaveLength(1);
    expect(fetchMock).toHaveBeenCalledTimes(5);
  });
});
