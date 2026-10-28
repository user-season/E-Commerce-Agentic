/**
 * Token storage – quản lý JWT access token trong bộ nhớ.
 * Không lưu vào localStorage để giảm thiểu XSS risk.
 * Token được giữ trong closure, mất khi reload trang (user cần login lại).
 */
let _accessToken: string | null = null;

export const tokenStore = {
  get: (): string | null => _accessToken,
  set: (token: string): void => {
    _accessToken = token;
  },
  clear: (): void => {
    _accessToken = null;
  },
};
