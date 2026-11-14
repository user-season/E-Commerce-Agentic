/**
 * HTTP client trung tâm.
 * Tự động đính kèm JWT Authorization header khi token tồn tại.
 * Mọi service đều dùng hàm `request` này thay vì gọi fetch trực tiếp.
 */
import { API_BASE_URL } from "./config";
import { tokenStore } from "./tokenStore";
import { throwIfNotOk } from "./errors";

export type RequestOptions = Omit<RequestInit, "body"> & {
  /** JSON body – sẽ được serialize tự động */
  data?: unknown;
  /** Query params thêm vào URL */
  params?: Record<string, string | number | boolean | undefined | null>;
};

function buildUrl(
  path: string,
  params?: Record<string, string | number | boolean | undefined | null>,
): string {
  const fullUrl = path.startsWith("http")
    ? new URL(path)
    : new URL(
        API_BASE_URL.replace(/\/$/, "") + "/" + path.replace(/^\//, ""),
      );

  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null) {
        fullUrl.searchParams.set(key, String(value));
      }
    }
  }
  return fullUrl.toString();
}

let refreshPromise: Promise<void> | null = null;

export async function refreshAccessToken(): Promise<void> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const response = await fetch(buildUrl("/auth/refresh"), {
        method: "POST",
        credentials: "include",
      });
      await throwIfNotOk(response);
      const payload = (await response.json()) as { access_token: string };
      tokenStore.set(payload.access_token);
    })().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

export async function request<T = unknown>(
  method: string,
  path: string,
  { data, params, headers, ...rest }: RequestOptions = {},
): Promise<T> {
  const url = buildUrl(path, params);
  const isRefreshRequest = new URL(url).pathname.endsWith("/auth/refresh");

  const send = (token: string | null) => {
    const mergedHeaders: HeadersInit = {
      ...(data !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(headers as Record<string, string> | undefined),
    };
    return fetch(url, {
      method,
      headers: mergedHeaders,
      credentials: "include",
      ...(data !== undefined ? { body: JSON.stringify(data) } : {}),
      ...rest,
    });
  };

  const sentToken = tokenStore.get();
  let response = await send(sentToken);
  if (response.status === 401 && !isRefreshRequest) {
    if (tokenStore.get() === sentToken) await refreshAccessToken();
    response = await send(tokenStore.get());
  }

  await throwIfNotOk(response);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

/** Shorthand helpers */
export const apiGet = <T>(path: string, options?: RequestOptions) =>
  request<T>("GET", path, options);

export const apiPost = <T>(path: string, data?: unknown, options?: RequestOptions) =>
  request<T>("POST", path, { ...options, data });

export const apiPatch = <T>(path: string, data?: unknown, options?: RequestOptions) =>
  request<T>("PATCH", path, { ...options, data });

export const apiDelete = <T = void>(path: string, options?: RequestOptions) =>
  request<T>("DELETE", path, options);
