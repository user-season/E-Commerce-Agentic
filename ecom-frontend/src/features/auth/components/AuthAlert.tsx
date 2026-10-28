import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import type { ReactNode } from "react";

export type AlertType = "success" | "error" | "info";

interface AuthAlertProps {
  type?: AlertType;
  title?: string;
  message?: string;
  children?: ReactNode;
  onClose?: () => void;
  className?: string;
}

export function AuthAlert({
  type = "info",
  title,
  message,
  children,
  onClose,
  className = "",
}: AuthAlertProps) {
  const Icon =
    type === "success"
      ? CheckCircle2
      : type === "error"
      ? AlertCircle
      : Info;

  return (
    <div
      className={`auth-alert auth-alert-${type}${className ? ` ${className}` : ""}`}
      role="alert"
      aria-live="polite"
    >
      <Icon className="auth-alert-icon" size={18} aria-hidden="true" />
      <div className="auth-alert-content">
        {title && <strong>{title}</strong>}
        {message && <span>{message}</span>}
        {children}
      </div>
      {onClose && (
        <button
          type="button"
          className="auth-alert-close"
          onClick={onClose}
          aria-label="Đóng thông báo"
        >
          <X size={15} />
        </button>
      )}
    </div>
  );
}
