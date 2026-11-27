import type { CSSProperties } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  X,
} from "lucide-react";
import {
  DEFAULT_TOAST_TITLE,
  dismissToast,
  inferToastVariant,
  pauseToast,
  resumeToast,
  useToasts,
  type ToastItem,
  type ToastVariant,
} from "../../lib/toast";
import "../../styles/toast.css";

interface ToastViewportProps {
  /** Fallback for callers or unit tests that provide a legacy string toast via ShopContext. */
  legacyMessage?: string;
  onDismissLegacy?: () => void;
}

function ToastIcon({ variant }: { variant: ToastVariant }) {
  switch (variant) {
    case "error":
      return <AlertCircle size={18} aria-hidden="true" />;
    case "warning":
      return <AlertTriangle size={18} aria-hidden="true" />;
    case "info":
      return <Info size={18} aria-hidden="true" />;
    default:
      return <CheckCircle2 size={18} aria-hidden="true" />;
  }
}

export function ToastViewport({
  legacyMessage,
  onDismissLegacy,
}: ToastViewportProps) {
  const storeToasts = useToasts();
  const trimmedLegacy = legacyMessage?.trim() ?? "";
  const hasMatchingStoreToast =
    trimmedLegacy.length > 0 &&
    storeToasts.some((item) => item.message === trimmedLegacy);

  const items: readonly ToastItem[] =
    trimmedLegacy && !hasMatchingStoreToast
      ? [
          {
            id: "legacy-shop-toast",
            message: trimmedLegacy,
            variant: inferToastVariant(trimmedLegacy),
            duration: 0,
            createdAt: 0,
            closing: false,
          },
          ...storeToasts,
        ]
      : storeToasts;

  if (items.length === 0) return null;

  return (
    <section
      className="sys-toast-viewport"
      aria-label="Thông báo hệ thống"
      aria-live="polite"
      aria-relevant="additions removals"
    >
      {items.map((item) => {
        const isLegacy = item.id === "legacy-shop-toast";
        const isAssertive = item.variant === "error" || item.variant === "warning";
        const title = item.title ?? DEFAULT_TOAST_TITLE[item.variant];
        const progressStyle =
          item.duration > 0
            ? ({ "--toast-duration": `${item.duration}ms` } as CSSProperties)
            : undefined;

        return (
          <div
            key={item.id}
            className={`sys-toast sys-toast--${item.variant}${item.closing ? " is-closing" : ""}`}
            role={isAssertive ? "alert" : "status"}
            aria-atomic="true"
            onMouseEnter={isLegacy ? undefined : () => pauseToast(item.id)}
            onMouseLeave={isLegacy ? undefined : () => resumeToast(item.id)}
            onFocus={isLegacy ? undefined : () => pauseToast(item.id)}
            onBlur={isLegacy ? undefined : () => resumeToast(item.id)}
          >
            <span className="sys-toast__icon">
              <ToastIcon variant={item.variant} />
            </span>

            <div className="sys-toast__body">
              <strong className="sys-toast__title">{title}</strong>
              <p className="sys-toast__message">{item.message}</p>
            </div>

            <button
              type="button"
              className="sys-toast__close"
              onClick={() => {
                if (isLegacy) {
                  onDismissLegacy?.();
                } else {
                  dismissToast(item.id);
                }
              }}
              aria-label="Đóng thông báo"
            >
              <X size={15} aria-hidden="true" />
            </button>

            {item.duration > 0 && (
              <span
                className="sys-toast__progress"
                style={progressStyle}
                aria-hidden="true"
              />
            )}
          </div>
        );
      })}
    </section>
  );
}
