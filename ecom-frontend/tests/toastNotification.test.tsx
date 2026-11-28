import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import {
  DEFAULT_TOAST_DURATION,
  EXIT_ANIMATION_MS,
  MAX_VISIBLE_TOASTS,
  clearToasts,
  getToastsSnapshot,
  inferToastVariant,
  toast,
  useErrorToast,
} from "../src/lib/toast";
import { ToastViewport } from "../src/components/ui/ToastViewport";

describe("system toast notification store", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    clearToasts();
  });

  afterEach(() => {
    clearToasts();
    vi.useRealTimers();
  });

  it("infers semantic variants from Vietnamese and English system messages", () => {
    expect(inferToastVariant("Đã thêm sản phẩm vào giỏ hàng")).toBe("success");
    expect(inferToastVariant("Đăng ký tài khoản thành công!")).toBe("success");
    expect(inferToastVariant("Cập nhật trạng thái thất bại")).toBe("error");
    expect(inferToastVariant("Không thể tải giỏ hàng.")).toBe("error");
    expect(inferToastVariant("Lý do phải có từ 3 đến 500 ký tự.")).toBe("warning");
    expect(inferToastVariant("Chưa đồng bộ được giỏ hàng")).toBe("warning");
    expect(inferToastVariant("Tính năng đăng nhập bằng Google sẽ sớm ra mắt.")).toBe("info");
  });

  it("queues stacked toasts newest-first and enforces max visible cap", () => {
    for (let i = 1; i <= MAX_VISIBLE_TOASTS + 2; i += 1) {
      toast.info(`Thông báo #${i}`);
    }

    const items = getToastsSnapshot();
    expect(items).toHaveLength(MAX_VISIBLE_TOASTS);
    expect(items[0].message).toBe(`Thông báo #${MAX_VISIBLE_TOASTS + 2}`);
    expect(items[items.length - 1].message).toBe("Thông báo #3");
  });

  it("deduplicates identical rapid notifications within the dedupe window", () => {
    const firstId = toast.success("Đã lưu thay đổi");
    const secondId = toast.success("Đã lưu thay đổi");

    expect(secondId).toBe(firstId);
    expect(getToastsSnapshot()).toHaveLength(1);
  });

  it("auto-dismisses after duration with closing animation and supports pause/resume", () => {
    const id = toast.success("Đã lưu địa chỉ mới");
    expect(getToastsSnapshot()).toHaveLength(1);

    vi.advanceTimersByTime(1000);
    toast.pause(id);

    vi.advanceTimersByTime(DEFAULT_TOAST_DURATION.success * 2);
    expect(getToastsSnapshot()).toHaveLength(1);
    expect(getToastsSnapshot()[0].closing).toBe(false);

    toast.resume(id);
    vi.advanceTimersByTime(DEFAULT_TOAST_DURATION.success - 1000);
    expect(getToastsSnapshot()[0]?.closing).toBe(true);

    vi.advanceTimersByTime(EXIT_ANIMATION_MS);
    expect(getToastsSnapshot()).toHaveLength(0);
  });

  it("ignores blank messages and supports immediate dismissal", () => {
    expect(toast.notify("   ")).toBe("");
    expect(getToastsSnapshot()).toHaveLength(0);

    const id = toast.error("Kiểm duyệt thất bại");
    toast.dismiss(id, { immediate: true });
    expect(getToastsSnapshot()).toHaveLength(0);
  });
});

describe("ToastViewport component rendering", () => {
  beforeEach(() => {
    clearToasts();
  });

  afterEach(() => {
    clearToasts();
  });

  it("returns empty markup when no notifications are active", () => {
    expect(renderToStaticMarkup(<ToastViewport />)).toBe("");
  });

  it("renders semantic variants with accessible roles, titles, and progress bars", () => {
    toast.success("Đã phê duyệt gian hàng");
    toast.error("Cập nhật trạng thái thất bại", { title: "Lỗi phân quyền" });
    toast.warning("Lý do phải có từ 3 đến 500 ký tự.");
    toast.info("Tính năng sẽ sớm ra mắt.");

    const html = renderToStaticMarkup(<ToastViewport />);

    expect(html).toContain('aria-label="Thông báo hệ thống"');
    expect(html).toContain("sys-toast--success");
    expect(html).toContain("sys-toast--error");
    expect(html).toContain("sys-toast--warning");
    expect(html).toContain("sys-toast--info");
    expect(html).toContain("Lỗi phân quyền");
    expect(html).toContain("Đã phê duyệt gian hàng");
    expect(html).toContain('role="status"');
    expect(html).toContain('role="alert"');
    expect(html).toContain("sys-toast__progress");
  });

  it("supports legacyMessage fallback without duplicating an active store toast", () => {
    const legacyHtml = renderToStaticMarkup(
      <ToastViewport legacyMessage="Đã đăng xuất thành công" />,
    );
    expect(legacyHtml).toContain("Đã đăng xuất thành công");
    expect(legacyHtml).toContain("sys-toast--success");
    expect(legacyHtml).toContain('role="status"');

    toast.success("Đã đăng xuất thành công");
    const dedupedHtml = renderToStaticMarkup(
      <ToastViewport legacyMessage="Đã đăng xuất thành công" />,
    );
    const occurrences = dedupedHtml.split("Đã đăng xuất thành công").length - 1;
    expect(occurrences).toBe(1);
  });

  it("exports useErrorToast hook for declarative error-to-toast notifications", () => {
    expect(typeof useErrorToast).toBe("function");
  });
});
