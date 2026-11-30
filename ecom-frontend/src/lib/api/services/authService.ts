/**
 * Auth service – đăng ký, đăng nhập, lấy thông tin user hiện tại.
 * Tương ứng với backend: POST /auth/register, POST /auth/login, GET /auth/me
 */
import { apiGet, apiPost, refreshAccessToken } from "../client";
import { isAuthOperationCurrent, tokenStore } from "../tokenStore";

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

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface AuthProvidersResponse {
  google_enabled: boolean;
  google_client_id: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface UserResponse {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  avatar_url?: string | null;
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
  const generation = tokenStore.beginAuthOperation();
  const token = await apiPost<TokenResponse>("/auth/login", {
    ...payload,
    email: payload.email.trim().toLowerCase(),
  });
  if (!tokenStore.set(token.access_token, generation)) {
    throw new Error("Authentication operation superseded");
  }
  try {
    const user = await apiGet<UserResponse>("/auth/me");
    if (!isAuthOperationCurrent(generation)) {
      throw new Error("Authentication operation superseded");
    }
    return user;
  } catch (error) {
    tokenStore.invalidate(generation);
    throw error;
  }
}

export async function getAuthProviders(): Promise<AuthProvidersResponse> {
  return apiGet<AuthProvidersResponse>("/auth/providers");
}

/**
 * Đăng nhập bằng Google ID token (Google Identity Services).
 */
export async function loginWithGoogle(credential: string): Promise<UserResponse> {
  const generation = tokenStore.beginAuthOperation();
  const token = await apiPost<TokenResponse>("/auth/google", { credential });
  if (!tokenStore.set(token.access_token, generation)) {
    throw new Error("Authentication operation superseded");
  }
  try {
    const user = await apiGet<UserResponse>("/auth/me");
    if (!isAuthOperationCurrent(generation)) {
      throw new Error("Authentication operation superseded");
    }
    return user;
  } catch (error) {
    tokenStore.invalidate(generation);
    throw error;
  }
}

export async function refresh(): Promise<void> {
  await refreshAccessToken();
}

let restoreGeneration: number | null = null;

export async function restoreSession(): Promise<UserResponse> {
  const generation = restoreGeneration ?? tokenStore.beginAuthOperation();
  restoreGeneration = generation;
  try {
    await refreshAccessToken(generation);
    if (!isAuthOperationCurrent(generation)) {
      throw new Error("Authentication operation superseded");
    }
    const user = await getMe();
    if (!isAuthOperationCurrent(generation)) {
      throw new Error("Authentication operation superseded");
    }
    return user;
  } catch (error) {
    tokenStore.invalidate(generation);
    throw error;
  } finally {
    if (restoreGeneration === generation) restoreGeneration = null;
  }
}

/** Lấy thông tin user hiện tại bằng access token trong bộ nhớ. */
export async function getMe(): Promise<UserResponse> {
  return apiGet<UserResponse>("/auth/me");
}

export async function changePassword(
  payload: ChangePasswordRequest,
): Promise<void> {
  return apiPost<void>("/auth/change-password", payload);
}

/** Thu hồi phiên trên server và xóa access token trong bộ nhớ. */
export async function logout(): Promise<void> {
  tokenStore.clear();
  await apiPost<void>("/auth/logout");
}
