import { useCallback } from "react";
import { ArrowRight, CheckCircle2, Home, LogIn, Timer } from "lucide-react";
import { Link } from "react-router";
import { useRedirectCountdown } from "../hooks/useRedirectCountdown";

interface RegisterSuccessNoticeProps {
  fullName: string;
  email: string;
  /** Thời gian đếm ngược (giây) trước khi tự động chuyển hướng */
  countdownSeconds?: number;
  /** Callback được gọi khi người dùng bấm chuyển ngay hoặc hết thời gian */
  onProceedToLogin: () => void;
}

export function RegisterSuccessNotice({
  fullName,
  email,
  countdownSeconds = 4,
  onProceedToLogin,
}: RegisterSuccessNoticeProps) {
  const handleComplete = useCallback(() => {
    onProceedToLogin();
  }, [onProceedToLogin]);

  const { secondsLeft } = useRedirectCountdown({
    seconds: countdownSeconds,
    onComplete: handleComplete,
  });

  return (
    <div className="auth-success-box" role="status" aria-live="polite">
      <div className="auth-success-icon-wrap">
        <CheckCircle2 size={32} />
      </div>

      <h2>Đăng ký tài khoản thành công!</h2>

      <p>
        Chào mừng <strong>{fullName}</strong>! Tài khoản của bạn với email{" "}
        <strong>{email}</strong> đã được tạo thành công trên hệ thống.
      </p>

      <div className="auth-countdown-tag">
        <Timer size={14} />
        <span>
          Tự động chuyển đến đăng nhập sau <strong>{secondsLeft}s</strong>
        </span>
      </div>

      <div className="auth-success-actions">
        <button
          type="button"
          className="auth-submit"
          onClick={onProceedToLogin}
          autoFocus
        >
          <LogIn size={18} /> Đăng nhập ngay bây giờ <ArrowRight size={18} />
        </button>

        <Link to="/" className="auth-plain-button" style={{ alignSelf: "center" }}>
          <Home size={15} /> Về trang chủ
        </Link>
      </div>
    </div>
  );
}
