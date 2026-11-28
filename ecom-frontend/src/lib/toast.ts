import { useEffect, useRef, useState } from "react";

export type ToastVariant = "success" | "error" | "warning" | "info";

export interface ToastOptions {
  variant?: ToastVariant;
  title?: string;
  duration?: number;
  id?: string;
}

export interface ToastItem {
  readonly id: string;
  readonly message: string;
  readonly title?: string;
  readonly variant: ToastVariant;
  readonly duration: number;
  readonly createdAt: number;
  readonly closing: boolean;
}

export const MAX_VISIBLE_TOASTS = 5;
export const EXIT_ANIMATION_MS = 220;
const DEDUPE_WINDOW_MS = 450;

export const DEFAULT_TOAST_TITLE: Record<ToastVariant, string> = {
  success: "Thành công",
  error: "Đã xảy ra lỗi",
  warning: "Lưu ý",
  info: "Thông báo",
};

export const DEFAULT_TOAST_DURATION: Record<ToastVariant, number> = {
  success: 3800,
  info: 4200,
  warning: 5000,
  error: 5500,
};

const ERROR_PATTERNS = [
  "thất bại",
  "không thể",
  "lỗi",
  "hết hàng",
  "không khả dụng",
  "đã tồn tại",
  "bị từ chối",
  "không tìm thấy",
  "mất kết nối",
  "failed",
  "error",
];

const WARNING_PATTERNS = [
  "cảnh báo",
  "chưa đồng bộ",
  "phải có từ",
  "phải từ",
  "vui lòng nhập",
  "cần ít nhất",
  "cần chú ý",
  "không hợp lệ",
  "tối đa",
  "ít nhất",
  "chưa có",
  "trùng khớp",
];

const INFO_PATTERNS = [
  "sớm ra mắt",
  "coming soon",
  "đang ",
  "hệ thống",
  "chờ admin",
  "bản nháp",
];

export function inferToastVariant(message: string): ToastVariant {
  const normalized = message.trim().toLowerCase();
  if (!normalized) return "info";
  if (ERROR_PATTERNS.some((keyword) => normalized.includes(keyword))) {
    return "error";
  }
  if (WARNING_PATTERNS.some((keyword) => normalized.includes(keyword))) {
    return "warning";
  }
  if (
    normalized.includes("đã ") ||
    normalized.includes("thành công") ||
    normalized.includes("hoàn tất")
  ) {
    return "success";
  }
  if (INFO_PATTERNS.some((keyword) => normalized.includes(keyword))) {
    return "info";
  }
  return "info";
}

type Listener = () => void;

interface TimerState {
  timeoutId: ReturnType<typeof setTimeout> | null;
  startedAt: number;
  remaining: number;
}

const listeners = new Set<Listener>();
const dismissTimers = new Map<string, TimerState>();
const removalTimers = new Map<string, ReturnType<typeof setTimeout>>();

let sequence = 0;
let toasts: readonly ToastItem[] = [];

function emit() {
  listeners.forEach((listener) => listener());
}

function clearDismissTimer(id: string) {
  const timer = dismissTimers.get(id);
  if (timer?.timeoutId !== null && timer?.timeoutId !== undefined) {
    clearTimeout(timer.timeoutId);
  }
  dismissTimers.delete(id);
}

function clearRemovalTimer(id: string) {
  const timer = removalTimers.get(id);
  if (timer !== undefined) {
    clearTimeout(timer);
    removalTimers.delete(id);
  }
}

function scheduleDismiss(id: string, delay: number) {
  clearDismissTimer(id);
  if (delay <= 0) return;

  const startedAt = Date.now();
  const timeoutId = setTimeout(() => {
    dismissTimers.delete(id);
    dismissToast(id);
  }, delay);

  dismissTimers.set(id, {
    timeoutId,
    startedAt,
    remaining: delay,
  });
}

function removeToastImmediately(id: string) {
  clearDismissTimer(id);
  clearRemovalTimer(id);
  const next = toasts.filter((item) => item.id !== id);
  if (next.length !== toasts.length) {
    toasts = next;
    emit();
  }
}

function normalizeOptions(
  message: string,
  optionsOrVariant?: ToastVariant | ToastOptions,
): Required<Pick<ToastOptions, "variant" | "duration">> & Pick<ToastOptions, "title" | "id"> {
  const opts: ToastOptions =
    typeof optionsOrVariant === "string"
      ? { variant: optionsOrVariant }
      : (optionsOrVariant ?? {});
  const variant = opts.variant ?? inferToastVariant(message);
  const duration =
    typeof opts.duration === "number" && Number.isFinite(opts.duration)
      ? Math.max(0, opts.duration)
      : DEFAULT_TOAST_DURATION[variant];

  return {
    variant,
    duration,
    title: opts.title,
    id: opts.id,
  };
}

export function notifyToast(
  message: string,
  optionsOrVariant?: ToastVariant | ToastOptions,
): string {
  const trimmed = message.trim();
  if (!trimmed) return "";

  const now = Date.now();
  const { variant, duration, title, id: customId } = normalizeOptions(trimmed, optionsOrVariant);

  const duplicate = toasts.find(
    (item) =>
      !item.closing &&
      ((customId && item.id === customId) ||
        (item.message === trimmed &&
          item.variant === variant &&
          now - item.createdAt <= DEDUPE_WINDOW_MS)),
  );

  if (duplicate) {
    const refreshed: ToastItem = {
      ...duplicate,
      title: title ?? duplicate.title,
      duration,
      createdAt: now,
      closing: false,
    };
    clearRemovalTimer(duplicate.id);
    toasts = [refreshed, ...toasts.filter((item) => item.id !== duplicate.id)];
    scheduleDismiss(refreshed.id, duration);
    emit();
    return refreshed.id;
  }

  const id = customId ?? `toast-${now}-${++sequence}`;
  const item: ToastItem = {
    id,
    message: trimmed,
    title,
    variant,
    duration,
    createdAt: now,
    closing: false,
  };

  const next = [item, ...toasts];
  if (next.length > MAX_VISIBLE_TOASTS) {
    const dropped = next.slice(MAX_VISIBLE_TOASTS);
    dropped.forEach((entry) => {
      clearDismissTimer(entry.id);
      clearRemovalTimer(entry.id);
    });
    toasts = next.slice(0, MAX_VISIBLE_TOASTS);
  } else {
    toasts = next;
  }

  scheduleDismiss(id, duration);
  emit();
  return id;
}

export function dismissToast(id?: string, options?: { immediate?: boolean }): void {
  const target = id
    ? toasts.find((item) => item.id === id)
    : toasts.find((item) => !item.closing);
  if (!target) return;

  if (options?.immediate) {
    removeToastImmediately(target.id);
    return;
  }

  if (target.closing) return;

  clearDismissTimer(target.id);
  toasts = toasts.map((item) =>
    item.id === target.id ? { ...item, closing: true } : item,
  );
  emit();

  clearRemovalTimer(target.id);
  const timer = setTimeout(() => {
    removeToastImmediately(target.id);
  }, EXIT_ANIMATION_MS);
  removalTimers.set(target.id, timer);
}

export function pauseToast(id: string): void {
  const timer = dismissTimers.get(id);
  if (!timer || timer.timeoutId === null) return;

  clearTimeout(timer.timeoutId);
  const elapsed = Date.now() - timer.startedAt;
  const remaining = Math.max(250, timer.remaining - elapsed);
  dismissTimers.set(id, {
    timeoutId: null,
    startedAt: Date.now(),
    remaining,
  });
}

export function resumeToast(id: string): void {
  const item = toasts.find((entry) => entry.id === id && !entry.closing);
  if (!item || item.duration <= 0) return;

  const timer = dismissTimers.get(id);
  if (!timer || timer.timeoutId !== null) return;

  scheduleDismiss(id, timer.remaining);
}

export function clearToasts(): void {
  dismissTimers.forEach((timer) => {
    if (timer.timeoutId !== null) clearTimeout(timer.timeoutId);
  });
  dismissTimers.clear();
  removalTimers.forEach((timer) => clearTimeout(timer));
  removalTimers.clear();

  if (toasts.length > 0) {
    toasts = [];
    emit();
  }
}

export function subscribeToasts(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function getToastsSnapshot(): readonly ToastItem[] {
  return toasts;
}

export function useToasts(): readonly ToastItem[] {
  const [items, setItems] = useState<readonly ToastItem[]>(getToastsSnapshot);

  useEffect(() => {
    setItems(getToastsSnapshot());
    return subscribeToasts(() => {
      setItems(getToastsSnapshot());
    });
  }, []);

  return items;
}

export function useErrorToast(
  error: string | null | undefined,
  options?: Omit<ToastOptions, "variant">,
): void {
  const lastToasted = useRef<string | null>(null);
  const title = options?.title;
  const duration = options?.duration;
  const id = options?.id;

  useEffect(() => {
    const trimmed = error?.trim() ?? "";
    if (!trimmed) {
      lastToasted.current = null;
      return;
    }
    if (lastToasted.current === trimmed) return;
    lastToasted.current = trimmed;
    notifyToast(trimmed, { variant: "error", title, duration, id });
  }, [error, title, duration, id]);
}

export const toast = {
  notify: notifyToast,
  success: (message: string, options?: Omit<ToastOptions, "variant">) =>
    notifyToast(message, { ...options, variant: "success" }),
  error: (message: string, options?: Omit<ToastOptions, "variant">) =>
    notifyToast(message, { ...options, variant: "error" }),
  warning: (message: string, options?: Omit<ToastOptions, "variant">) =>
    notifyToast(message, { ...options, variant: "warning" }),
  info: (message: string, options?: Omit<ToastOptions, "variant">) =>
    notifyToast(message, { ...options, variant: "info" }),
  dismiss: dismissToast,
  pause: pauseToast,
  resume: resumeToast,
  clear: clearToasts,
};
