import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "../context/ThemeContext";
import * as notificationService from "../services/notificationService";
import type { NotificationItem, NotificationsResponse } from "../types/notification";
import { AppLayout } from "./AppLayout";

let mockUser: {
  id: number;
  email: string;
  full_name: string;
  role: string;
} | null = null;

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: mockUser,
    isLoading: false,
    login: vi.fn(),
    changePassword: vi.fn(),
    logout: vi.fn(),
  }),
}));

function makeNotif(overrides: Partial<NotificationItem> = {}): NotificationItem {
  return {
    id: 1,
    category: "RESOURCE_EXCHANGE",
    title: "Request Approved",
    message: "Your request was approved.",
    link_path: "/resources",
    is_read: false,
    read_at: null,
    created_at: new Date().toISOString(),
    ...overrides,
  };
}

function makeResponse(
  notifications: NotificationItem[],
  unreadCount = notifications.filter((n) => !n.is_read).length
): NotificationsResponse {
  return {
    notifications,
    unread_count: unreadCount,
    pagination: {
      page: 1,
      per_page: 5,
      total: unreadCount,
      total_pages: unreadCount > 0 ? Math.ceil(unreadCount / 5) : 0,
    },
    categories: Array.from(new Set(notifications.map((n) => n.category))).sort(),
  };
}

function renderLayout(title = "Dashboard") {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <MemoryRouter initialEntries={["/"]}>
          <Routes>
            <Route
              path="/"
              element={
                <AppLayout title={title}>
                  <div data-testid="outside-area">Page Content</div>
                </AppLayout>
              }
            />
            <Route path="/resources" element={<div>Resources Target</div>} />
            <Route path="/notifications" element={<div>Notifications Target</div>} />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("AppLayout notification bell & role navigation", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    mockUser = {
      id: 1,
      email: "student@campus.edu",
      full_name: "Test Student",
      role: "STUDENT",
    };
  });

  it("displays accurate unread badge, caps at 99+, and opens latest unread items", async () => {
    const items = Array.from({ length: 6 }, (_, i) =>
      makeNotif({ id: i + 1, title: `Unread Alert ${i + 1}` })
    );
    const listSpy = vi
      .spyOn(notificationService, "listNotifications")
      .mockResolvedValue(makeResponse(items, 120));

    renderLayout();

    await waitFor(() => {
      expect(screen.getByTestId("notification-badge")).toHaveTextContent("99+");
    });
    expect(listSpy).toHaveBeenCalledWith({ unread_only: true, page: 1, per_page: 5 });

    fireEvent.click(screen.getByRole("button", { name: /Open notifications \(120 unread\)/i }));

    expect(screen.getByRole("region", { name: /Notifications dropdown/i })).toBeInTheDocument();
    expect(screen.getByText("Unread Alert 1")).toBeInTheDocument();
    expect(screen.getByText("Unread Alert 5")).toBeInTheDocument();
    expect(screen.queryByText("Unread Alert 6")).not.toBeInTheDocument();
  });

  it("closes dropdown on Escape key and outside click", async () => {
    vi.spyOn(notificationService, "listNotifications").mockResolvedValue(
      makeResponse([makeNotif()])
    );

    renderLayout();

    const bell = await screen.findByRole("button", { name: /Open notifications \(1 unread\)/i });
    fireEvent.click(bell);
    expect(screen.getByRole("region", { name: /Notifications dropdown/i })).toBeInTheDocument();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("region", { name: /Notifications dropdown/i })).not.toBeInTheDocument();

    fireEvent.click(bell);
    expect(screen.getByRole("region", { name: /Notifications dropdown/i })).toBeInTheDocument();

    fireEvent.mouseDown(screen.getByTestId("outside-area"));
    expect(screen.queryByRole("region", { name: /Notifications dropdown/i })).not.toBeInTheDocument();
  });

  it("marks a notification read and navigates to its safe internal link when clicked", async () => {
    const item = makeNotif({ id: 42, title: "Book Ready", link_path: "/resources" });
    vi.spyOn(notificationService, "listNotifications").mockResolvedValue(makeResponse([item]));
    const readSpy = vi
      .spyOn(notificationService, "markNotificationRead")
      .mockResolvedValue({ ...item, is_read: true, read_at: new Date().toISOString() });

    renderLayout();

    fireEvent.click(await screen.findByRole("button", { name: /Open notifications \(1 unread\)/i }));
    fireEvent.click(screen.getByText("Book Ready"));

    await waitFor(() => {
      expect(readSpy).toHaveBeenCalledWith(42);
      expect(screen.getByText("Resources Target")).toBeInTheDocument();
    });
  });

  it("falls back to /notifications when clicking a notification with an unsafe link", async () => {
    const item = makeNotif({
      id: 99,
      title: "Suspicious Link",
      link_path: "https://evil.example/phish",
    });
    vi.spyOn(notificationService, "listNotifications").mockResolvedValue(makeResponse([item]));
    const readSpy = vi
      .spyOn(notificationService, "markNotificationRead")
      .mockResolvedValue({ ...item, is_read: true });

    renderLayout();

    fireEvent.click(await screen.findByRole("button", { name: /Open notifications \(1 unread\)/i }));
    fireEvent.click(screen.getByText("Suspicious Link"));

    await waitFor(() => {
      expect(readSpy).toHaveBeenCalledWith(99);
      expect(screen.getByText("Notifications Target")).toBeInTheDocument();
    });
  });

  it("supports mark all read in dropdown and shows empty state", async () => {
    const listSpy = vi
      .spyOn(notificationService, "listNotifications")
      .mockResolvedValueOnce(makeResponse([makeNotif()]))
      .mockResolvedValueOnce(makeResponse([], 0));
    const readAllSpy = vi
      .spyOn(notificationService, "markAllNotificationsRead")
      .mockResolvedValue(1);

    renderLayout();

    fireEvent.click(await screen.findByRole("button", { name: /Open notifications \(1 unread\)/i }));
    fireEvent.click(screen.getByRole("button", { name: /Mark all read/i }));

    await waitFor(() => {
      expect(readAllSpy).toHaveBeenCalledTimes(1);
      expect(listSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText("No unread notifications.")).toBeInTheDocument();
    });
  });

  it("shows loading state and error state with retry", async () => {
    const listSpy = vi
      .spyOn(notificationService, "listNotifications")
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce(makeResponse([makeNotif({ title: "Recovered Alert" })]));

    renderLayout();

    fireEvent.click(await screen.findByRole("button", { name: /Open notifications/i }));
    await waitFor(() => {
      expect(screen.getByText("Could not load notifications.")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText("Recovered Alert")).toBeInTheDocument();
    });
  });

  it("enforces role-based sidebar links and skips notification fetch when logged out", () => {
    mockUser = null;
    const listSpy = vi.spyOn(notificationService, "listNotifications");
    const { unmount } = renderLayout();
    expect(listSpy).not.toHaveBeenCalled();
    expect(screen.queryByText("Administration")).not.toBeInTheDocument();
    unmount();

    mockUser = {
      id: 2,
      email: "admin@campus.edu",
      full_name: "Campus Admin",
      role: "ADMINISTRATOR",
    };
    listSpy.mockResolvedValue(makeResponse([]));
    renderLayout();
    expect(screen.getByText("Administration")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Departments" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Analytics" })).toBeInTheDocument();
  });
});
