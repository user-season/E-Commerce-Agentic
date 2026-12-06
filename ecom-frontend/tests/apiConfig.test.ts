import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

it("uses the Vite API URL configured for the browser", async () => {
  vi.stubEnv("VITE_API_BASE_URL", "http://localhost:18000/api/v1");
  vi.resetModules();

  const { API_BASE_URL } = await import("../src/lib/api/config");

  expect(API_BASE_URL).toBe("http://localhost:18000/api/v1");
});

it("uses the local backend when no API URL is configured", async () => {
  vi.stubEnv("VITE_API_BASE_URL", undefined);
  vi.resetModules();

  const { API_BASE_URL } = await import("../src/lib/api/config");

  expect(API_BASE_URL).toBe("http://localhost:8000/api/v1");
});

it("aligns loopback API hostname with browser hostname to keep refresh cookies same-site", async () => {
  const { resolveApiBaseUrl } = await import("../src/lib/api/config");

  expect(resolveApiBaseUrl("http://127.0.0.1:8000/api/v1", "localhost")).toBe(
    "http://localhost:8000/api/v1",
  );
  expect(resolveApiBaseUrl("http://localhost:8000/api/v1", "127.0.0.1")).toBe(
    "http://127.0.0.1:8000/api/v1",
  );
  expect(resolveApiBaseUrl("https://api.naoh.vn/api/v1", "localhost")).toBe(
    "https://api.naoh.vn/api/v1",
  );
});
