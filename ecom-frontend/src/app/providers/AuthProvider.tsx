import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { AUTH_SESSION_KEY, DEMO_ACCOUNT } from "../../data/auth";
import { normalizeEmail } from "../../features/auth/utils/validation";
import type { AuthUser, RegisterPayload } from "../../features/auth/types";

type AuthContextValue = {
  user: AuthUser | null;
  isAuthenticated: boolean;
  loginDemo: (email: string, password: string) => boolean;
  registerDemo: (payload: RegisterPayload) => void;
  logout: () => void;
  updateProfile: (
    fields: Partial<Pick<AuthUser, "name" | "email" | "phone">>,
  ) => void;
};
const AuthContext = createContext<AuthContextValue | null>(null);

function readDemoSession(): AuthUser | null {
  try {
    const stored: unknown = JSON.parse(
      sessionStorage.getItem(AUTH_SESSION_KEY) ?? "null",
    );
    if (!stored || typeof stored !== "object") return null;
    const user = stored as Partial<AuthUser>;
    return typeof user.id === "string" &&
      typeof user.name === "string" &&
      typeof user.email === "string"
      ? {
          id: user.id,
          name: user.name,
          email: user.email,
          ...(typeof user.phone === "string" ? { phone: user.phone } : {}),
        }
      : null;
  } catch {
    return null;
  }
}

/**
 * UI-only authentication demonstration.
 * Never store passwords or treat this context as proof of authentication.
 * Production: use FastAPI sessions / httpOnly cookies, refresh flow and backend authorization.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(readDemoSession);

  useEffect(() => {
    try {
      if (user) sessionStorage.setItem(AUTH_SESSION_KEY, JSON.stringify(user));
      else sessionStorage.removeItem(AUTH_SESSION_KEY);
    } catch {
      /* Storage may be unavailable in private mode. */
    }
  }, [user]);

  const loginDemo = (email: string, password: string): boolean => {
    const valid =
      normalizeEmail(email) === DEMO_ACCOUNT.email &&
      password === DEMO_ACCOUNT.password;
    if (valid)
      setUser({
        id: DEMO_ACCOUNT.id,
        name: DEMO_ACCOUNT.name,
        email: DEMO_ACCOUNT.email,
      });
    return valid;
  };

  const registerDemo = ({ name, email, phone }: RegisterPayload): void => {
    // Demo registration creates a temporary local session, NOT a server account.
    setUser({
      id: `demo-registration-${Date.now()}`,
      name: name.trim(),
      email: normalizeEmail(email),
      ...(phone.trim() ? { phone: phone.trim() } : {}),
    });
  };

  const logout = () => setUser(null);
  const updateProfile = (
    fields: Partial<Pick<AuthUser, "name" | "email" | "phone">>,
  ) => setUser((u) => (u ? { ...u, ...fields } : null));
  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        loginDemo,
        registerDemo,
        logout,
        updateProfile,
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
