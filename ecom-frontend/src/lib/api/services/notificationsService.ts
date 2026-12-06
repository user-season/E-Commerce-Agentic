/**
 * Notifications service – đọc, cập nhật trạng thái đã đọc và xóa thông báo tài khoản.
 * Tương ứng backend:
 *   GET    /notifications
 *   PATCH  /notifications/:id
 *   POST   /notifications/read-all
 *   DELETE /notifications/:id
 */
import { apiDelete, apiGet, apiPatch, apiPost } from "../client";

export interface NotificationRead {
  id: string;
  category: string;
  title: string;
  body: string;
  link_url: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationPage {
  items: NotificationRead[];
  unread_count: number;
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface NotificationQuery {
  page?: number;
  page_size?: number;
  unread_only?: boolean;
  category?: string;
}

export interface MarkAllReadResponse {
  updated_count: number;
  unread_count: number;
}

export async function listNotifications(
  query: NotificationQuery = {},
): Promise<NotificationPage> {
  const params: Record<string, string | number | boolean> = {
    page: query.page ?? 1,
    page_size: query.page_size ?? 15,
  };
  if (query.unread_only) params.unread_only = true;
  if (query.category) params.category = query.category;
  return apiGet<NotificationPage>("/notifications", { params });
}

export async function setNotificationRead(
  notificationId: string,
  isRead: boolean,
): Promise<NotificationRead> {
  return apiPatch<NotificationRead>(`/notifications/${notificationId}`, {
    is_read: isRead,
  });
}

export async function markAllNotificationsRead(): Promise<MarkAllReadResponse> {
  return apiPost<MarkAllReadResponse>("/notifications/read-all");
}

export async function deleteNotification(notificationId: string): Promise<void> {
  return apiDelete<void>(`/notifications/${notificationId}`);
}
