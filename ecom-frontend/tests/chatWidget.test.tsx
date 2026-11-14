import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

const seam = vi.hoisted(() => ({
  isOpen: false,
  stateIndex: 0,
  auth: { user: null, isAuthenticated: false },
  navigate: vi.fn(),
  location: { pathname: "/", search: "" },
}));

vi.mock("react", async (importOriginal) => ({
  ...await importOriginal<typeof import("react")>(),
  useState: (initial: unknown) => {
    const index = seam.stateIndex++;
    const value = index === 0 ? seam.isOpen : initial;
    return [typeof value === "function" ? value() : value, vi.fn()];
  },
  useEffect: vi.fn(),
  useRef: (initial: unknown) => ({ current: initial }),
}));
vi.mock("react-router", () => ({
  Link: ({ to, children, ...props }: { to: string; children: unknown }) => <a href={to} {...props}>{children as never}</a>,
  useNavigate: () => seam.navigate,
  useLocation: () => seam.location,
}));
vi.mock("../src/app/providers/AuthProvider", () => ({ useAuth: () => seam.auth }));
vi.mock("../src/lib/api/services/chatService", () => ({ sendMessage: vi.fn() }));

import { ChatWidget } from "../src/components/chat/ChatWidget";

function renderWidget() {
  seam.stateIndex = 0;
  return renderToStaticMarkup(<ChatWidget />);
}

beforeEach(() => {
  seam.isOpen = false;
  seam.auth = { user: null, isAuthenticated: false };
});

describe("ChatWidget accessibility", () => {
  it("only references the chat panel while it is mounted", () => {
    const closedMarkup = renderWidget();
    expect(closedMarkup).not.toContain('aria-controls="chat-panel"');

    seam.isOpen = true;
    const openMarkup = renderWidget();
    expect(openMarkup).toContain('<section id="chat-panel"');
    expect(openMarkup).toContain('aria-controls="chat-panel"');
  });

  it("renders a login action for guests and does not expose the composer", () => {
    seam.location = { pathname: "/products", search: "?q=headphones" };
    seam.isOpen = true;

    const markup = renderWidget();

    expect(markup).toContain("Đăng nhập để trò chuyện");
    expect(markup).toContain('aria-label="Đóng trợ lý mua sắm"');
    expect(markup).not.toContain('id="chat-message-input"');
  });
});
