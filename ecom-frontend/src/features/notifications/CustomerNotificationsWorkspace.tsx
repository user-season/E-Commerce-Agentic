import { useEffect, useState } from "react";
import { Link } from "react-router";
import {
  ApiError,
  notificationsService,
  type NotificationPage,
  type NotificationRead,
} from "../../lib/api";
import {
  Empty,
  PageHeading,
  Pill,
} from "../marketplace/components/WorkspaceLayout";
import { toast } from "../../lib/toast";

const PAGE_SIZE = 15;

const CATEGORY_LABELS: Record<string, string> = {
  order: "Đơn hàng",
  review: "Đánh giá",
  message: "Tin nhắn",
  seller: "Gian hàng",
  system: "Hệ thống",
};

function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category;
}

function formatDateTime(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString("vi-VN");
}

function safeInternalPath(linkUrl: string | null): string | null {
  if (!linkUrl || !linkUrl.startsWith("/") || linkUrl.startsWith("//")) {
    return null;
  }
  return linkUrl;
}

export function CustomerNotificationsWorkspace() {
  const [data, setData] = useState<NotificationPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [category, setCategory] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const [workingId, setWorkingId] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    notificationsService
      .listNotifications({
        page,
        page_size: PAGE_SIZE,
        unread_only: unreadOnly,
        category: category || undefined,
      })
      .then((result) => {
        if (cancelled) return;
        if (result.total_pages > 0 && page > result.total_pages) {
          setPage(result.total_pages);
          return;
        }
        setData(result);
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          const message =
            cause instanceof ApiError
              ? cause.message
              : "Không thể tải danh sách thông báo.";
          setError(message);
          toast.error(message, { id: "notifications-load-error" });
          setData(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, unreadOnly, category, refreshKey]);

  const handleToggleRead = async (item: NotificationRead) => {
    if (workingId || markingAll) return;
    setWorkingId(item.id);
    try {
      const updated = await notificationsService.setNotificationRead(
        item.id,
        !item.is_read,
      );
      setData((current) => {
        if (!current) return current;
        const delta = updated.is_read === item.is_read ? 0 : updated.is_read ? -1 : 1;
        const nextItems =
          unreadOnly && updated.is_read
            ? current.items.filter((row) => row.id !== updated.id)
            : current.items.map((row) =>
                row.id === updated.id ? updated : row,
              );
        return {
          ...current,
          items: nextItems,
          unread_count: Math.max(0, current.unread_count + delta),
          total:
            unreadOnly && updated.is_read
              ? Math.max(0, current.total - 1)
              : current.total,
        };
      });
      toast.success(
        updated.is_read
          ? "Đã đánh dấu thông báo là đã đọc."
          : "Đã đánh dấu thông báo là chưa đọc.",
      );
      if (unreadOnly && updated.is_read) {
        setRefreshKey((value) => value + 1);
      }
    } catch (cause: unknown) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Không thể cập nhật trạng thái thông báo.",
      );
    } finally {
      setWorkingId(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (markingAll || workingId || !data || data.unread_count === 0) return;
    setMarkingAll(true);
    try {
      await notificationsService.markAllNotificationsRead();
      setData((current) => {
        if (!current) return current;
        return {
          ...current,
          unread_count: 0,
          items: unreadOnly
            ? []
            : current.items.map((item) => ({
                ...item,
                is_read: true,
              })),
          total: unreadOnly ? 0 : current.total,
        };
      });
      toast.success("Đã đánh dấu tất cả thông báo là đã đọc.");
      if (unreadOnly) {
        setPage(1);
        setRefreshKey((value) => value + 1);
      }
    } catch (cause: unknown) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Không thể đánh dấu tất cả thông báo đã đọc.",
      );
    } finally {
      setMarkingAll(false);
    }
  };

  const handleDelete = async (item: NotificationRead) => {
    if (workingId || markingAll) return;
    setWorkingId(item.id);
    try {
      await notificationsService.deleteNotification(item.id);
      setData((current) => {
        if (!current) return current;
        return {
          ...current,
          items: current.items.filter((row) => row.id !== item.id),
          total: Math.max(0, current.total - 1),
          unread_count: item.is_read
            ? current.unread_count
            : Math.max(0, current.unread_count - 1),
        };
      });
      toast.success("Đã xóa thông báo.");
      setRefreshKey((value) => value + 1);
    } catch (cause: unknown) {
      toast.error(
        cause instanceof ApiError
          ? cause.message
          : "Không thể xóa thông báo.",
      );
    } finally {
      setWorkingId(null);
    }
  };

  const unreadCount = data?.unread_count ?? 0;
  const totalPages = data?.total_pages ?? 0;

  return (
    <>
      <PageHeading
        title="Thông báo"
        description={
          unreadCount > 0
            ? `Bạn có ${unreadCount} thông báo chưa đọc được đồng bộ từ hệ thống.`
            : "Cập nhật trạng thái đơn hàng, đánh giá, tin nhắn và hoạt động tài khoản."
        }
        action={
          unreadCount > 0 ? (
            <button
              type="button"
              className="mini-link"
              disabled={markingAll || loading}
              onClick={() => void handleMarkAllRead()}
            >
              {markingAll ? "Đang cập nhật…" : "Đánh dấu tất cả đã đọc"}
            </button>
          ) : undefined
        }
      />

      <div className="workspace-toolbar notification-toolbar">
        <select
          aria-label="Lọc trạng thái đọc"
          value={unreadOnly ? "unread" : "all"}
          onChange={(event) => {
            setUnreadOnly(event.target.value === "unread");
            setPage(1);
          }}
        >
          <option value="all">Tất cả thông báo</option>
          <option value="unread">Chưa đọc ({unreadCount})</option>
        </select>

        <select
          aria-label="Lọc danh mục thông báo"
          value={category}
          onChange={(event) => {
            setCategory(event.target.value);
            setPage(1);
          }}
        >
          <option value="">Tất cả danh mục</option>
          {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>

        <button
          type="button"
          className="mini-link"
          disabled={loading}
          onClick={() => setRefreshKey((value) => value + 1)}
        >
          Làm mới
        </button>
      </div>

      {loading ? (
        <div className="workspace-card">
          <p role="status">Đang tải thông báo...</p>
        </div>
      ) : error ? (
        <div className="workspace-card" role="alert">
          <p>{error}</p>
          <button
            type="button"
            onClick={() => setRefreshKey((value) => value + 1)}
          >
            Thử lại
          </button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <Empty
          title={
            unreadOnly
              ? "Bạn không có thông báo chưa đọc"
              : "Bạn chưa có thông báo nào"
          }
          detail="Các cập nhật về đơn hàng, phản hồi đánh giá và tin nhắn từ gian hàng sẽ xuất hiện tại đây."
        />
      ) : (
        <div className="workspace-stack">
          {data.items.map((item) => {
            const internalLink = safeInternalPath(item.link_url);
            const isBusy = workingId === item.id || markingAll;
            return (
              <article
                key={item.id}
                className={`workspace-card notification-card ${item.is_read ? "is-read" : "is-unread"}`}
              >
                <div className="notification-card-main">
                  <div className="notification-card-head">
                    <strong>
                      {!item.is_read && <span className="notification-dot" aria-hidden="true">●</span>}
                      {item.title}
                    </strong>
                    <Pill status={categoryLabel(item.category)} />
                  </div>
                  <p>{item.body}</p>
                  <div className="notification-card-meta">
                    <small>{formatDateTime(item.created_at)}</small>
                    {internalLink && (
                      <Link
                        className="notification-inline-link"
                        to={internalLink}
                        onClick={() => {
                          if (!item.is_read) {
                            void notificationsService
                              .setNotificationRead(item.id, true)
                              .catch(() => {});
                          }
                        }}
                      >
                        Xem chi tiết →
                      </Link>
                    )}
                  </div>
                </div>

                <div className="notification-card-actions">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleToggleRead(item)}
                  >
                    {item.is_read ? "Đánh dấu chưa đọc" : "Đánh dấu đã đọc"}
                  </button>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleDelete(item)}
                  >
                    Xóa
                  </button>
                </div>
              </article>
            );
          })}

          {totalPages > 1 && (
            <nav
              aria-label="Phân trang thông báo"
              className="workspace-row"
            >
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((current) => current - 1)}
              >
                Trước
              </button>
              <span>
                Trang {page} / {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages || loading}
                onClick={() => setPage((current) => current + 1)}
              >
                Tiếp
              </button>
            </nav>
          )}
        </div>
      )}
    </>
  );
}
