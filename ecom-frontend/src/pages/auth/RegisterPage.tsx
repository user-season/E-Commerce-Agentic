import { useState, useCallback, useEffect, type FormEvent } from "react";
import { Link, useNavigate, useLocation } from "react-router";
import { ArrowRight, LockKeyhole, Mail, UserRound } from "lucide-react";
import { AuthShell } from "../../features/auth/components/AuthShell";
import { AuthField } from "../../features/auth/components/AuthField";
import { PasswordChecklist } from "../../features/auth/components/PasswordChecklist";
import { GoogleAuthButton } from "../../features/auth/components/GoogleAuthButton";
import { AuthenticatedNotice } from "../../features/auth/components/AuthenticatedNotice";
import { RegisterSuccessNotice } from "../../features/auth/components/RegisterSuccessNotice";
import { validateRegister } from "../../features/auth/utils/validation";
import type {
  FieldErrors,
  RegisterFields,
  AuthLocationState,
} from "../../features/auth/types";
import { useAuth } from "../../app/providers/AuthProvider";
import { toast } from "../../lib/toast";

const emptyForm: RegisterFields = {
  name: "",
  email: "",
  phone: "",
  password: "",
  confirm_password: "",
  acceptTerms: false,
};

export default function RegisterPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, register, loginWithGoogle, authError, clearAuthError } =
    useAuth();
  const [fields, setFields] = useState<RegisterFields>(emptyForm);
  const [errors, setErrors] = useState<FieldErrors<RegisterFields>>({});
  const [submitting, setSubmitting] = useState(false);
  const [registeredUser, setRegisteredUser] = useState<{
    name: string;
    email: string;
  } | null>(null);

  useEffect(() => {
    if (!authError) return;
    toast.error(authError, { id: "auth-register-error" });
    clearAuthError();
  }, [authError, clearAuthError]);

  const handleProceedToLogin = useCallback(() => {
    if (!registeredUser) return;
    const rawFrom: unknown = (location.state as AuthLocationState | null)?.from;
    navigate("/auth/login", {
      replace: true,
      state: {
        from: rawFrom,
        registeredEmail: registeredUser.email,
        successMessage:
          "Đăng ký tài khoản thành công! Vui lòng nhập mật khẩu để đăng nhập.",
      } satisfies AuthLocationState,
    });
  }, [navigate, location.state, registeredUser]);

  const update = (
    key: keyof Omit<RegisterFields, "acceptTerms">,
    value: string,
  ) => {
    setFields((previous) => ({ ...previous, [key]: value }));
    setErrors((previous) => ({ ...previous, [key]: undefined }));
    clearAuthError();
  };

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors = validateRegister(fields);
    setErrors(nextErrors);
    const firstError = Object.values(nextErrors).find(Boolean);
    if (firstError) {
      toast.warning(firstError, { id: "auth-register-validation" });
      return;
    }
    setSubmitting(true);
    try {
      const user = await register(
        fields.name,
        fields.email,
        fields.password,
        fields.confirm_password,
      );
      // Lưu thông tin người dùng vừa đăng ký thành công để hiển thị thông báo
      setRegisteredUser({
        name: user.full_name || fields.name,
        email: user.email || fields.email,
      });
      // Kích hoạt toast thông báo
      toast.success("Đăng ký tài khoản thành công! Vui lòng đăng nhập.");
    } catch {
      // Lỗi đã được ghi vào authError bởi AuthProvider và hiển thị qua toast
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogleCredential = async (credential: string) => {
    setSubmitting(true);
    try {
      const loggedUser = await loginWithGoogle(credential);
      toast.success("Đăng nhập bằng Google thành công!");
      if (loggedUser.roles.includes("ADMIN")) {
        navigate("/admin", { replace: true });
      } else if (loggedUser.roles.includes("SELLER")) {
        navigate("/seller", { replace: true });
      } else {
        navigate("/", { replace: true });
      }
    } catch {
      // Lỗi đã được ghi vào authError bởi AuthProvider và hiển thị qua toast
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      type="register"
      eyebrow="THAM GIA CỘNG ĐỒNG NAOH"
      title={registeredUser ? "Đăng ký thành công." : "Tạo tài khoản mới."}
      description={
        registeredUser
          ? "Tài khoản của bạn đã được khởi tạo thành công trên hệ thống NAOH."
          : "Tạo hồ sơ để bắt đầu mua sắm, lưu giỏ hàng và khám phá những ưu đãi dành cho thành viên."
      }
    >
      {isAuthenticated ? (
        <AuthenticatedNotice />
      ) : registeredUser ? (
        <RegisterSuccessNotice
          fullName={registeredUser.name}
          email={registeredUser.email}
          countdownSeconds={4}
          onProceedToLogin={handleProceedToLogin}
        />
      ) : (
        <>
          <GoogleAuthButton
            disabled={submitting}
            text="signup_with"
            onCredential={handleGoogleCredential}
          />
          <div className="auth-divider">
            <span>hoặc đăng ký bằng email</span>
          </div>
          <form className="auth-form" onSubmit={onSubmit} noValidate>
            <div className="auth-form-grid">
              <AuthField
                id="register-name"
                label="Họ và tên"
                icon={UserRound}
                placeholder="Nguyễn Văn A"
                autoComplete="name"
                value={fields.name}
                onChange={(value) => update("name", value)}
                error={errors.name}
                required
              />
            </div>
            <AuthField
              id="register-email"
              label="Địa chỉ email"
              icon={Mail}
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={fields.email}
              onChange={(value) => update("email", value)}
              error={errors.email}
              required
            />
            <AuthField
              id="register-password"
              label="Mật khẩu"
              icon={LockKeyhole}
              type="password"
              autoComplete="new-password"
              placeholder="Tạo mật khẩu mạnh (tối thiểu 12 ký tự)"
              value={fields.password}
              onChange={(value) => update("password", value)}
              error={errors.password}
              required
            />
            {fields.password && (
              <PasswordChecklist password={fields.password} />
            )}
            <AuthField
              id="register-confirm"
              label="Xác nhận mật khẩu"
              icon={LockKeyhole}
              type="password"
              autoComplete="new-password"
              placeholder="Nhập lại mật khẩu"
              value={fields.confirm_password}
              onChange={(value) => update("confirm_password", value)}
              error={errors.confirm_password}
              required
            />
            <label className="auth-checkbox auth-terms">
              <input
                type="checkbox"
                checked={fields.acceptTerms}
                onChange={(event) => {
                  setFields((previous) => ({
                    ...previous,
                    acceptTerms: event.target.checked,
                  }));
                  setErrors((previous) => ({
                    ...previous,
                    acceptTerms: undefined,
                  }));
                }}
              />{" "}
              Tôi đồng ý với điều khoản dịch vụ của NAOH.
            </label>
            {errors.acceptTerms && (
              <p className="auth-field-error" role="alert">
                {errors.acceptTerms}
              </p>
            )}
            <button className="auth-submit" type="submit" disabled={submitting}>
              {submitting ? (
                "Đang tạo tài khoản…"
              ) : (
                <>
                  Tạo tài khoản <ArrowRight size={18} />
                </>
              )}
            </button>
          </form>
          <p className="auth-switch">
            Đã có tài khoản?{" "}
            <Link to="/auth/login" state={location.state}>
              Đăng nhập ngay <ArrowRight size={15} />
            </Link>
          </p>
        </>
      )}
    </AuthShell>
  );
}
