import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  useRef,
  type ReactNode,
} from "react";
import { authService, usersService, ApiError } from "../../lib/api";
import type { UserResponse } from "../../lib/api/services/authService";
import type {
  DeleteAccountPayload,
  ProfileUpdate,
} from "../../lib/api/services/usersService";
import { tokenStore } from "../../lib/api/tokenStore";
import { toast } from "../../lib/toast";

// ─── Context types ───────────────────────────────────────────────────────────

export type AuthUser = {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  avatarUrl: string | null;
  status: string;
  roles: string[];
};

type AuthStatus = "idle" | "loading" | "authenticated" | "unauthenticated";

export type AuthContextValue = {
  user: AuthUser | null;
  status: AuthStatus;
  isAuthenticated: boolean;
  /** Quyền quản trị viên hệ thống */
  isAdmin: boolean;
  /** Quyền người bán / chủ gian hàng */
  isSeller: boolean;
  /** Quyền khách hàng */
  isCustomer: boolean;
  /** Kiểm tra xem user có vai trò cụ thể không */
  hasRole: (role: string) => boolean;
  /** Đăng nhập thực qua API backend */
  login: (email: string, password: string) => Promise<AuthUser>;
  /** Đăng nhập bằng Google ID token qua API backend */
  loginWithGoogle: (credential: string) => Promise<AuthUser>;
  /** Đăng ký tài khoản mới qua API backend (trả về thông tin user đã tạo) */
  register: (
    full_name: string,
    email: string,
    password: string,
    confirm_password: string,
  ) => Promise<UserResponse>;
  /** Cập nhật hồ sơ cá nhân lên máy chủ */
  updateProfile: (payload: ProfileUpdate) => Promise<AuthUser>;
  /** Xóa tài khoản hiện tại trên máy chủ */
  deleteAccount: (payload: DeleteAccountPayload) => Promise<void>;
  /** Đăng xuất – thu hồi phiên trên server và xóa token trong bộ nhớ */
  logout: () => void;
  /** Lỗi xác thực gần nhất (null nếu không có lỗi) */
  authError: string | null;
  clearAuthError: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

// ─── Helper: map backend UserResponse → AuthUser ─────────────────────────────

function mapUser(u: UserResponse): AuthUser {
  const roles =
    Array.isArray(u.roles) && u.roles.length > 0 ? u.roles : ["CUSTOMER"];
  return {
    id: u.id,
    name: u.full_name,
    email: u.email,
    phone: u.phone ?? null,
    avatarUrl: u.avatar_url ?? null,
    status: u.status,
    roles,
  };
}

// ─── Provider ────────────────────────────────────────────────────────────────

/**
 * AuthProvider kết nối thực tế tới FastAPI backend.
 * Token JWT được lưu trong bộ nhớ (tokenStore) – bảo mật, không lưu localStorage.
 * Phân quyền dựa trên roles được truy vấn trực tiếp từ database.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [authError, setAuthError] = useState<string | null>(null);
  const authOperation = useRef(0);

  /** Khôi phục phiên bằng refresh cookie khi khởi động app */
  useEffect(() => {
    let active = true;
    const operation = ++authOperation.current;
    setStatus("loading");
    authService
      .restoreSession()
      .then((data) => {
        if (!active || operation !== authOperation.current) return;
        setAuthError(null);
        setUser(mapUser(data));
        setStatus("authenticated");
      })
      .catch(() => {
        if (!active || operation !== authOperation.current) return;
        setUser(null);
        setStatus("unauthenticated");
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      const operation = ++authOperation.current;
      setAuthError(null);
      setStatus("loading");
      try {
        const data = await authService.login({ email, password });
        const mapped = mapUser(data);
        if (operation !== authOperation.current) throw new Error("Authentication operation superseded");
        setUser(mapped);
        setStatus("authenticated");
        return mapped;
      } catch (err) {
        if (operation === authOperation.current) {
          setUser(null);
          setStatus("unauthenticated");
          const message =
            err instanceof ApiError ? err.message : "Đăng nhập thất bại";
          setAuthError(message);
        }
        throw err;
      }
    },
    [],
  );

  const register = useCallback(
    async (
      full_name: string,
      email: string,
      password: string,
      confirm_password: string,
    ): Promise<UserResponse> => {
      setAuthError(null);
      try {
        const createdUser = await authService.register({
          full_name,
          email,
          password,
          confirm_password,
        });
        return createdUser;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : "Đăng ký thất bại";
        setAuthError(message);
        throw err;
      }
    },
    [],
  );

  const loginWithGoogle = useCallback(async (credential: string): Promise<AuthUser> => {
    const operation = ++authOperation.current;
    setAuthError(null);
    setStatus("loading");
    try {
      const data = await authService.loginWithGoogle(credential);
      const mapped = mapUser(data);
      if (operation !== authOperation.current) {
        throw new Error("Authentication operation superseded");
      }
      setUser(mapped);
      setStatus("authenticated");
      return mapped;
    } catch (err) {
      if (operation === authOperation.current) {
        setUser(null);
        setStatus("unauthenticated");
        const message =
          err instanceof ApiError
            ? err.message
            : "Đăng nhập bằng Google thất bại";
        setAuthError(message);
      }
      throw err;
    }
  }, []);

  const updateProfile = useCallback(async (payload: ProfileUpdate): Promise<AuthUser> => {
    const updated = await usersService.updateProfile(payload);
    const mapped = mapUser(updated);
    setUser(mapped);
    return mapped;
  }, []);

  const deleteAccount = useCallback(async (payload: DeleteAccountPayload): Promise<void> => {
    await usersService.deleteMyAccount(payload);
    ++authOperation.current;
    tokenStore.clear();
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  const logout = useCallback(() => {
    const operation = ++authOperation.current;
    setUser(null);
    setStatus("unauthenticated");
    void authService.logout().catch(() => {
      if (operation === authOperation.current) {
        const message = "Không thể thu hồi phiên đăng nhập trên máy chủ";
        setAuthError(message);
        toast.error(message);
      }
    });
  }, []);

  const clearAuthError = useCallback(() => setAuthError(null), []);

  const isAdmin = Boolean(user?.roles?.includes("ADMIN"));
  const isSeller = Boolean(user?.roles?.includes("SELLER"));
  const isCustomer =
    Boolean(user && !isAdmin && !isSeller) ||
    Boolean(user?.roles?.includes("CUSTOMER"));

  const hasRole = useCallback(
    (role: string) => Boolean(user?.roles?.includes(role)),
    [user],
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        status,
        isAuthenticated: status === "authenticated",
        isAdmin,
        isSeller,
        isCustomer,
        hasRole,
        login,
        loginWithGoogle,
        register,
        updateProfile,
        deleteAccount,
        logout,
        authError,
        clearAuthError,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be called inside AuthProvider");
  return context;
}
