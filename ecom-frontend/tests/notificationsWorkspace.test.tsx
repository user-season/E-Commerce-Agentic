import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  deleteNotification,
  listNotifications,
  markAllNotificationsRead,
  setNotificationRead,
} from "../src/lib/api/services/notificationsService";
import { CustomerNotificationsWorkspace } from "../src/features/notifications/CustomerNotificationsWorkspace";

const seam = vi.hoisted(() => ({
  slots: [] as any[],
  cursor: 0,
  effects: [] as Array<() => void>,
  listNotifications: vi.fn(),
  setNotificationRead: vi.fn(),
  markAllNotificationsRead: vi.fn(),
  deleteNotification: vi.fn(),
}));

vi.mock("react", async (original) => ({
  ...(await original<typeof import("react")>()),
  useState(initial: any) {
    const i = seam.cursor++;
    if (!(i in seam.slots)) {
      seam.slots[i] = typeof initial === "function" ? initial() : initial;
    }
    return [
      seam.slots[i],
      (next: any) => {
        seam.slots[i] =
          typeof next === "function" ? next(seam.slots[i]) : next;
      },
    ];
  },
  useEffect(effect: () => any, deps: any[]) {
    const i = seam.cursor++;
    const previous = seam.slots[i];
    if (!previous || deps.some((value, j) => !Object.is(value, previous.deps[j]))) {
      previous?.cleanup?.();
      const state = { deps, cleanup: undefined as any };
      seam.slots[i] = state;
      seam.effects.push(() => {
        state.cleanup = effect();
      });
    }
  },
}));
vi.mock("react-router", () => ({ Link: "a" }));
vi.mock("../src/lib/api", () => ({
  ApiError: class extends Error {},
  notificationsService: {
    listNotifications: (...args: any[]) => seam.listNotifications(...args),
    setNotificationRead: (...args: any[]) => seam.setNotificationRead(...args),
    markAllNotificationsRead: (...args: any[]) =>
      seam.markAllNotificationsRead(...args),
    deleteNotification: (...args: any[]) => seam.deleteNotification(...args),
  },
}));
vi.mock("../src/features/marketplace/components/WorkspaceLayout", () => ({
  Empty: ({ title }: { title: string }) => title,
  PageHeading: ({ title, description }: { title: string; description?: string }) =>
    `${title} ${description ?? ""}`,
  Pill: ({ status }: { status: string }) => status,
}));

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

function render(Component: () => any) {
  seam.cursor = 0;
  const tree = Component();
  seam.effects.splice(0).forEach((effect) => effect());
  return tree;
}

async function settle(Component: () => any) {
  let tree = render(Component);
  for (let i = 0; i < 6; i++) {
    await Promise.resolve();
    tree = render(Component);
  }
  return tree;
}

function flatten(node: any): string {
  if (Array.isArray(node)) return node.map(flatten).join(" ");
  if (!node || typeof node !== "object") return String(node ?? "");
  if (typeof node.type === "function") return flatten(node.type(node.props));
  return flatten(node.props?.children);
}

afterEach(() => vi.unstubAllGlobals());

describe("notifications API service contracts", () => {
  it("requests paginated notifications with optional unread and category filters", async () => {
    const payload = {
      items: [],
      unread_count: 2,
      page: 2,
      page_size: 15,
      total: 17,
      total_pages: 2,
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(payload));
    vi.stubGlobal("fetch", fetchMock);

    const result = await listNotifications({
      page: 2,
      page_size: 15,
      unread_only: true,
      category: "order",
    });

    expect(result).toEqual(payload);
    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("/notifications?");
    expect(url).toContain("page=2");
    expect(url).toContain("page_size=15");
    expect(url).toContain("unread_only=true");
    expect(url).toContain("category=order");
  });

  it("patches single notification read status, marks all read, and deletes notifications", async () => {
    const updated = {
      id: "notif-1",
      category: "order",
      title: "Đặt hàng thành công",
      body: "Đơn hàng #NAOH-1 đã được ghi nhận.",
      link_url: "/account/orders/order-1",
      is_read: true,
      read_at: "2026-11-27T08:00:00Z",
      created_at: "2026-11-27T07:55:00Z",
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(updated))
      .mockResolvedValueOnce(jsonResponse({ updated_count: 3, unread_count: 0 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    expect(await setNotificationRead("notif-1", true)).toEqual(updated);
    expect(String(fetchMock.mock.calls[0][0])).toContain("/notifications/notif-1");
    expect(fetchMock.mock.calls[0][1].method).toBe("PATCH");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ is_read: true });

    expect(await markAllNotificationsRead()).toEqual({ updated_count: 3, unread_count: 0 });
    expect(String(fetchMock.mock.calls[1][0])).toContain("/notifications/read-all");
    expect(fetchMock.mock.calls[1][1].method).toBe("POST");

    await deleteNotification("notif-1");
    expect(String(fetchMock.mock.calls[2][0])).toContain("/notifications/notif-1");
    expect(fetchMock.mock.calls[2][1].method).toBe("DELETE");
  });
});

describe("CustomerNotificationsWorkspace API rendering", () => {
  beforeEach(() => {
    seam.slots = [];
    seam.cursor = 0;
    seam.effects = [];
    seam.listNotifications.mockReset();
    seam.setNotificationRead.mockReset();
    seam.markAllNotificationsRead.mockReset();
    seam.deleteNotification.mockReset();
  });

  it("loads durable notifications from API and renders unread state and deep link", async () => {
    seam.listNotifications.mockResolvedValue({
      items: [
        {
          id: "notif-1",
          category: "order",
          title: "Đơn hàng đã giao thành công",
          body: "Đơn hàng #NAOH-99 đã giao.",
          link_url: "/account/orders/order-99",
          is_read: false,
          read_at: null,
          created_at: "2026-11-27T08:00:00Z",
        },
      ],
      unread_count: 1,
      page: 1,
      page_size: 15,
      total: 1,
      total_pages: 1,
    });

    const tree = await settle(CustomerNotificationsWorkspace);
    const text = flatten(tree);
    expect(seam.listNotifications).toHaveBeenCalledWith(
      expect.objectContaining({ page: 1, page_size: 15, unread_only: false }),
    );
    expect(text).toContain("Đơn hàng đã giao thành công");
    expect(text).toContain("Đơn hàng #NAOH-99 đã giao.");
    expect(text).toContain("Xem chi tiết →");
    expect(text).toContain("Đánh dấu đã đọc");
  });

  it("shows a retryable error when notifications cannot be loaded", async () => {
    seam.listNotifications.mockRejectedValue(new Error("server unavailable"));

    const tree = await settle(CustomerNotificationsWorkspace);
    const text = flatten(tree);
    expect(text).toContain("Không thể tải danh sách thông báo.");
    expect(text).toContain("Thử lại");
  });
});
