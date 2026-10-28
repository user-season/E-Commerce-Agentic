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

export async function request<T = unknown>(
  method: string,
  path: string,
  { data, params, headers, ...rest }: RequestOptions = {},
): Promise<T> {
  const token = tokenStore.get();
  const mergedHeaders: HeadersInit = {
    ...(data !== undefined ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(headers as Record<string, string> | undefined),
  };

  const response = await fetch(buildUrl(path, params), {
    method,
    headers: mergedHeaders,
    ...(data !== undefined ? { body: JSON.stringify(data) } : {}),
    ...rest,
  });

  await throwIfNotOk(response);

  // 204 No Content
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
