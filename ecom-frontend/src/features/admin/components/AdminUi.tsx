import type { ReactNode } from "react";

export function AdminPageHeader({
  eyebrow,
  title,
  count,
  countTone = "default",
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  count?: number;
  countTone?: "default" | "warn";
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <header className="adm-header">
      <div>
        {eyebrow && <span className="adm-eyebrow">{eyebrow}</span>}
        <h1 className="adm-title">
          {title}
          {typeof count === "number" && (
            <span className={`adm-count-chip ${countTone === "warn" ? "warn" : ""}`}>
              {count.toLocaleString("vi-VN")}
            </span>
          )}
        </h1>
        {description && <p className="adm-subtitle">{description}</p>}
      </div>
      {actions && <div className="adm-header-actions">{actions}</div>}
    </header>
  );
}

type BadgeTone = "good" | "warn" | "danger" | "info" | "neutral";

const STATUS_META: Record<string, { label: string; tone: BadgeTone }> = {
  active: { label: "Hoạt động", tone: "good" },
  approved: { label: "Đã duyệt", tone: "good" },
  published: { label: "Đang hiển thị", tone: "good" },
  visible: { label: "Hiển thị", tone: "good" },
  completed: { label: "Hoàn tất", tone: "good" },
  succeeded: { label: "Thành công", tone: "good" },
  delivered: { label: "Đã giao", tone: "good" },
  DELIVERED: { label: "Đã giao", tone: "good" },
  COMPLETED: { label: "Hoàn tất", tone: "good" },
  CONFIRMED: { label: "Đã xác nhận", tone: "info" },
  SHIPPED: { label: "Đang giao", tone: "info" },
  IN_PROGRESS: { label: "Đang xử lý", tone: "info" },
  PROCESSING: { label: "Đang xử lý", tone: "info" },
  processing: { label: "Đang xử lý", tone: "info" },
  pending: { label: "Chờ duyệt", tone: "warn" },
  PENDING: { label: "Chờ xử lý", tone: "warn" },
  requested: { label: "Đã yêu cầu", tone: "warn" },
  checking: { label: "Đang kiểm tra", tone: "info" },
  unknown: { label: "Chưa xác định", tone: "neutral" },
  suspended: { label: "Đã khóa", tone: "danger" },
  rejected: { label: "Từ chối", tone: "danger" },
  cancelled: { label: "Đã hủy", tone: "danger" },
  CANCELLED: { label: "Đã hủy", tone: "danger" },
  failed: { label: "Thất bại", tone: "danger" },
  unavailable: { label: "Mất kết nối", tone: "danger" },
  draft: { label: "Bản nháp", tone: "neutral" },
};

export function AdminStatusBadge({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return (
    <span className={`adm-badge ${meta.tone}`} title={status}>
      <span className="adm-badge-dot" aria-hidden="true" />
      {meta.label}
    </span>
  );
}

export function AdminEmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="adm-empty">
      <span className="adm-empty-icon" aria-hidden="true">
        {icon}
      </span>
      <h3>{title}</h3>
      {description && <p>{description}</p>}
      {action}
    </div>
  );
}

export function initials(name: string | null | undefined, fallback = "AD"): string {
  const clean = (name ?? "").trim();
  if (!clean) return fallback;
  const parts = clean.split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function shortUuid(value: string, head = 8, tail = 4): string {
  if (value.length <= head + tail + 2) return value;
  return `${value.slice(0, head)}…${value.slice(-tail)}`;
}
