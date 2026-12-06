/**
 * Token storage – quản lý JWT access token trong bộ nhớ.
 * Không lưu vào localStorage để giảm thiểu XSS risk.
 * Token được giữ trong closure, mất khi reload trang (user cần login lại).
 */
let _accessToken: string | null = null;
let _generation = 0;

export const tokenStore = {
  get: (): string | null => _accessToken,
  generation: (): number => _generation,
  beginAuthOperation: (): number => {
    _accessToken = null;
    _generation += 1;
    return _generation;
  },
  set: (token: string, generation = _generation): boolean => {
    if (generation !== _generation) return false;
    _accessToken = token;
    return true;
  },
  clear: (generation?: number): boolean => {
    if (generation !== undefined && generation !== _generation) return false;
    _generation += 1;
    _accessToken = null;
    return true;
  },
  invalidate: (generation: number): boolean => {
    if (generation !== _generation) return false;
    _generation += 1;
    _accessToken = null;
    return true;
  },
};

export function isAuthOperationCurrent(generation: number): boolean {
  return generation === _generation;
}
