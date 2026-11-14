/**
 * Auth service – đăng ký, đăng nhập, lấy thông tin user hiện tại.
 * Tương ứng với backend: POST /auth/register, POST /auth/login, GET /auth/me
 */
import { apiGet, apiPost, refreshAccessToken } from "../client";
import { tokenStore } from "../tokenStore";

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
  confirm_password?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface UserResponse {
  id: string;
  email: string;
  full_name: string;
  status: string;
  roles?: string[];
}

// ─── Service functions ───────────────────────────────────────────────────────

/**
 * Đăng ký tài khoản mới.
 * Trả về thông tin user vừa tạo (chưa login tự động).
 */
export async function register(
  payload: RegisterRequest,
): Promise<UserResponse> {
  return apiPost<UserResponse>("/auth/register", {
    ...payload,
    email: payload.email.trim().toLowerCase(),
    full_name: payload.full_name.trim(),
  });
}

/**
 * Đăng nhập – lưu access token vào tokenStore và trả về thông tin user.
 */
export async function login(payload: LoginRequest): Promise<UserResponse> {
  const token = await apiPost<TokenResponse>("/auth/login", {
    ...payload,
    email: payload.email.trim().toLowerCase(),
  });
  tokenStore.set(token.access_token);
  try {
    return await apiGet<UserResponse>("/auth/me");
  } catch (error) {
    tokenStore.clear();
    throw error;
  }
}

export async function refresh(): Promise<void> {
  await refreshAccessToken();
}

export async function restoreSession(): Promise<UserResponse> {
  await refresh();
  return getMe();
}

/** Lấy thông tin user hiện tại bằng access token trong bộ nhớ. */
export async function getMe(): Promise<UserResponse> {
  return apiGet<UserResponse>("/auth/me");
}

/** Thu hồi phiên trên server và xóa access token trong bộ nhớ. */
export async function logout(): Promise<void> {
  tokenStore.clear();
  await apiPost<void>("/auth/logout");
}
