/**
 * API base URL từ biến môi trường Vite.
 * Fallback về localhost khi không cấu hình và tự đồng bộ cặp loopback
 * (localhost <-> 127.0.0.1) với hostname trình duyệt đang mở để cookie
 * refresh_token (SameSite=Lax) luôn cùng site (same-site).
 */
const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1"]);

export function resolveApiBaseUrl(
  configuredUrl: string | undefined,
  browserHostname?: string,
): string {
  const raw = configuredUrl ?? "http://localhost:8000/api/v1";
  const host =
    browserHostname ??
    (typeof window !== "undefined" ? window.location?.hostname : undefined);
  if (!host || !LOOPBACK_HOSTS.has(host)) {
    return raw;
  }
  try {
    const parsed = new URL(raw);
    if (LOOPBACK_HOSTS.has(parsed.hostname) && parsed.hostname !== host) {
      parsed.hostname = host;
      return parsed.toString().replace(/\/$/, "");
    }
  } catch {
    // Giữ nguyên raw nếu là relative URL hoặc không parse được
  }
  return raw;
}

export const API_BASE_URL = resolveApiBaseUrl(
  import.meta.env.VITE_API_BASE_URL as string | undefined,
);
