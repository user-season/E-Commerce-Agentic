/**
 * Auth service – đăng ký, đăng nhập, lấy thông tin user hiện tại.
 * Tương ứng với backend: POST /auth/register, POST /auth/login, GET /auth/me
 */
import { apiGet, apiPost } from "../client";
import { tokenStore } from "../tokenStore";

// ─── Types khớp với backend schemas ─────────────────────────────────────────

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
  confirmPassword: string;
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
  console.log(payload);
  return apiPost<UserResponse>("/auth/register", payload);
}

/**
 * Đăng nhập – lưu access token vào tokenStore và trả về thông tin user.
 */
export async function login(payload: LoginRequest): Promise<UserResponse> {
  const token = await apiPost<TokenResponse>("/auth/login", payload);
  tokenStore.set(token.access_token);
  return apiGet<UserResponse>("/auth/me");
}

/**
 * Lấy thông tin user hiện tại (yêu cầu token hợp lệ).
 */
export async function getMe(): Promise<UserResponse> {
  return apiGet<UserResponse>("/auth/me");
}

/**
 * Đăng xuất – xóa token khỏi bộ nhớ.
 * Backend dùng stateless JWT nên không cần gọi API.
 */
export function logout(): void {
  tokenStore.clear();
}
