import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { ArrowRight, LockKeyhole, Mail } from "lucide-react";
import { AuthShell } from "../../features/auth/components/AuthShell";
import { AuthField } from "../../features/auth/components/AuthField";
import { GoogleAuthButton } from "../../features/auth/components/GoogleAuthButton";
import { AuthenticatedNotice } from "../../features/auth/components/AuthenticatedNotice";
import { AuthAlert } from "../../features/auth/components/AuthAlert";
import { validateLogin } from "../../features/auth/utils/validation";
import type {
  FieldErrors,
  LoginFields,
  AuthLocationState,
} from "../../features/auth/types";
import { useAuth } from "../../app/providers/AuthProvider";
import { toast } from "../../lib/toast";

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const authState = location.state as AuthLocationState | null;

  const { isAuthenticated, login, authError, clearAuthError } = useAuth();

  const [fields, setFields] = useState<LoginFields>(() => ({
    email:
      typeof authState?.registeredEmail === "string"
        ? authState.registeredEmail
        : "",
    password: "",
  }));
  const [successNotice, setSuccessNotice] = useState<string | null>(() =>
    typeof authState?.successMessage === "string"
      ? authState.successMessage
      : null,
  );
  const [errors, setErrors] = useState<FieldErrors<LoginFields>>({});
  const [submitting, setSubmitting] = useState(false);

  const hasRegisteredEmail = Boolean(authState?.registeredEmail);

  const update = (key: keyof LoginFields, value: string) => {
    setFields((previous) => ({ ...previous, [key]: value }));
    setErrors((previous) => ({ ...previous, [key]: undefined }));
    clearAuthError();
    if (successNotice) {
      setSuccessNotice(null);
    }
  };

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors = validateLogin(fields);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    setSubmitting(true);
    try {
      const loggedUser = await login(fields.email, fields.password);
      const rawFrom: unknown = authState?.from;
      const validFrom =
        typeof rawFrom === "string" &&
        rawFrom.startsWith("/") &&
        !rawFrom.startsWith("//")
          ? rawFrom
          : null;

      let redirect = "/";
      if (loggedUser.roles.includes("ADMIN")) {
        redirect =
          validFrom && validFrom.startsWith("/admin") ? validFrom : "/admin";
      } else if (loggedUser.roles.includes("SELLER")) {
        redirect =
          validFrom && validFrom.startsWith("/seller") ? validFrom : "/seller";
      } else {
        // Customer
        if (
          validFrom &&
          !validFrom.startsWith("/admin") &&
          !validFrom.startsWith("/seller")
        ) {
          redirect = validFrom;
        } else {
          redirect = "/";
        }
      }
      navigate(redirect, { replace: true });
    } catch {
      // Lỗi đã được ghi vào authError bởi AuthProvider
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      type="login"
      eyebrow="RẤT VUI KHI BẠN QUAY LẠI"
      title="Chào mừng trở lại."
      description="Đăng nhập để lưu những sản phẩm yêu thích và tiếp tục hành trình mua sắm cùng NAOH."
    >
      {isAuthenticated ? (
        <AuthenticatedNotice />
      ) : (
        <>
          <GoogleAuthButton
            onDemoClick={() =>
              toast.info("Tính năng đăng nhập bằng Google sẽ sớm ra mắt.")
            }
          />
          <div className="auth-divider">
            <span>hoặc đăng nhập bằng email</span>
          </div>

          {successNotice && (
            <AuthAlert
              type="success"
              message={successNotice}
              onClose={() => setSuccessNotice(null)}
            />
          )}

          {authError && (
            <AuthAlert
              type="error"
              message={authError}
              onClose={clearAuthError}
            />
          )}

          <form className="auth-form" onSubmit={onSubmit} noValidate>
            <AuthField
              id="login-email"
              label="Địa chỉ email"
              icon={Mail}
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={fields.email}
              onChange={(value) => update("email", value)}
              error={errors.email}
              required
              autoFocus={!hasRegisteredEmail}
            />
            <AuthField
              id="login-password"
              label="Mật khẩu"
              icon={LockKeyhole}
              type="password"
              autoComplete="current-password"
              placeholder="Nhập mật khẩu"
              value={fields.password}
              onChange={(value) => update("password", value)}
              error={errors.password}
              required
              autoFocus={hasRegisteredEmail}
            />
            <div className="auth-form-row">
              <span className="auth-form-tip">Phiên đăng nhập trong tab</span>
            </div>
            <button className="auth-submit" type="submit" disabled={submitting}>
              {submitting ? (
                "Đang đăng nhập…"
              ) : (
                <>
                  Đăng nhập <ArrowRight size={18} />
                </>
              )}
            </button>
          </form>
          <p className="auth-switch">
            Chưa có tài khoản?{" "}
            <Link to="/auth/register" state={location.state}>
              Tạo tài khoản mới <ArrowRight size={15} />
            </Link>
          </p>
        </>
      )}
    </AuthShell>
  );
}
