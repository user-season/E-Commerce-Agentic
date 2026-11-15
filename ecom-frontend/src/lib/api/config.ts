/**
 * API base URL từ biến môi trường Vite.
 * Fallback về localhost khi không cấu hình.
 */
export const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  "http://localhost:8000/api/v1";
