import { useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, Mail } from "lucide-react";
import { Link } from "react-router";
import { AuthField } from "../../features/auth/components/AuthField";
import { AuthShell } from "../../features/auth/components/AuthShell";
import { isValidEmail } from "../../features/auth/utils/validation";
import { toast } from "../../lib/toast";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!isValidEmail(email)) {
      const message = "Vui lòng nhập email hợp lệ.";
      setError(message);
      toast.warning(message, { id: "forgot-email-validation" });
      return;
    }
    setSubmitted(true);
    toast.info("Tính năng khôi phục mật khẩu sẽ sớm ra mắt.");
  };
  return (
    <AuthShell
      type="forgot"
      eyebrow="KHÔI PHỤC TÀI KHOẢN"
      title="Quên mật khẩu?"
      description="Nhập email của bạn để bắt đầu quá trình khôi phục"
    >
      {submitted ? (
        <div className="auth-success-panel">
          <CheckCircle2 size={42} />
          <h2>Coming soon</h2>
          {/* <p>
            Giao diện xác nhận đã sẵn sàng. Khi kết nối FastAPI, hệ thống sẽ gửi
            liên kết đặt lại mật khẩu qua email.
          </p> */}
          <Link className="auth-submit" to="/auth/login">
            Quay lại đăng nhập <ArrowRight size={18} />
          </Link>
        </div>
      ) : (
        <form className="auth-form" onSubmit={submit} noValidate>
          <AuthField
            id="forgot-email"
            label="Địa chỉ email"
            icon={Mail}
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={email}
            onChange={(value) => {
              setEmail(value);
              setError("");
            }}
            error={error}
            required
          />
          <button className="auth-submit" type="submit">
            Tiếp tục <ArrowRight size={18} />
          </button>
          <p className="auth-switch">
            <Link to="/auth/login">Quay lại đăng nhập</Link>
          </p>
        </form>
      )}
    </AuthShell>
  );
}
