import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "../context/ThemeContext";
import * as notificationService from "../services/notificationService";
import type { NotificationItem, NotificationsResponse } from "../types/notification";
import { NotificationsPage } from "./NotificationsPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: 1,
      email: "student@campus.edu",
      full_name: "Test Student",
      role: "STUDENT",
    },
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
    title: "Resource Approved",
    message: "Your book request was approved.",
    link_path: "/resources",
    is_read: false,
    read_at: null,
    created_at: new Date().toISOString(),
    ...overrides,
  };
}

function makeResponse(
  notifications: NotificationItem[],
  overrides: Partial<NotificationsResponse> = {}
): NotificationsResponse {
  return {
    notifications,
    unread_count: overrides.unread_count ?? notifications.filter((n) => !n.is_read).length,
    pagination: overrides.pagination ?? {
      page: 1,
      per_page: 10,
      total: notifications.length,
      total_pages: notifications.length > 0 ? 1 : 0,
    },
    categories: overrides.categories ?? ["LOST_FOUND", "NOTICE", "RESOURCE_EXCHANGE"],
  };
}

function renderPage() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <MemoryRouter initialEntries={["/notifications"]}>
          <Routes>
            <Route path="/notifications" element={<NotificationsPage />} />
            <Route path="/resources" element={<div>Resources Page</div>} />
            <Route path="/lost-found" element={<div>Lost &amp; Found Page</div>} />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("NotificationsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders title, message, category, timestamp, and read/unread badges", async () => {
    const items = [
      makeNotif({ id: 1, title: "Unread Alert", is_read: false, category: "RESOURCE_EXCHANGE" }),
      makeNotif({
        id: 2,
        title: "Read Notice",
        message: "Old circular",
        is_read: true,
        category: "NOTICE",
      }),
    ];
    vi.spyOn(notificationService, "listNotifications").mockImplementation(async (params) => {
      if (params?.per_page === 5) return makeResponse([items[0]], { unread_count: 1 });
      return makeResponse(items, { unread_count: 1 });
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("Unread Alert")).toBeInTheDocument();
      expect(screen.getByText("Read Notice")).toBeInTheDocument();
    });
    expect(screen.getByText("Notification Center (1 unread)")).toBeInTheDocument();
    expect(screen.getByText("Resource Exchange", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Unread", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Read", { selector: "span" })).toBeInTheDocument();
    expect(screen.getAllByText("Just now").length).toBeGreaterThanOrEqual(2);
  });

  it("supports All/Unread toggle, backend-driven category filter, and pagination", async () => {
    const listSpy = vi
      .spyOn(notificationService, "listNotifications")
      .mockImplementation(async (params) => {
        if (params?.per_page === 5) return makeResponse([], { unread_count: 2 });
        if (params?.page === 2) {
          return makeResponse([makeNotif({ id: 11, title: "Page 2 Alert" })], {
            unread_count: 2,
            pagination: { page: 2, per_page: 10, total: 11, total_pages: 2 },
            categories: ["LOST_FOUND", "NOTICE", "RESOURCE_EXCHANGE"],
          });
        }
        if (params?.category === "LOST_FOUND") {
          return makeResponse(
            [makeNotif({ id: 5, title: "Found Wallet", category: "LOST_FOUND" })],
            {
              unread_count: 2,
              pagination: { page: 1, per_page: 10, total: 1, total_pages: 1 },
              categories: ["LOST_FOUND", "NOTICE", "RESOURCE_EXCHANGE"],
            }
          );
        }
        return makeResponse([makeNotif({ id: 1, title: "Page 1 Alert" })], {
          unread_count: 2,
          pagination: { page: 1, per_page: 10, total: 11, total_pages: 2 },
          categories: ["LOST_FOUND", "NOTICE", "RESOURCE_EXCHANGE"],
        });
      });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("Page 1 Alert")).toBeInTheDocument();
    });
    expect(screen.getByText("Page 1 of 2 (11 total)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    await waitFor(() => {
      expect(screen.getByText("Page 2 Alert")).toBeInTheDocument();
    });
    expect(listSpy).toHaveBeenCalledWith({
      unread_only: false,
      category: undefined,
      page: 2,
      per_page: 10,
    });

    // Category filter resets page back to 1
    fireEvent.change(screen.getByLabelText("Filter by category"), {
      target: { value: "LOST_FOUND" },
    });
    await waitFor(() => {
      expect(screen.getByText("Found Wallet")).toBeInTheDocument();
    });
    expect(listSpy).toHaveBeenCalledWith({
      unread_only: false,
      category: "LOST_FOUND",
      page: 1,
      per_page: 10,
    });

    // Switching to Unread passes unread_only: true
    fireEvent.click(screen.getByRole("button", { name: "Unread" }));
    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledWith({
        unread_only: true,
        category: "LOST_FOUND",
        page: 1,
        per_page: 10,
      });
    });
  });

  it("marks individual notification read, supports Mark All Read, and navigates on click", async () => {
    const item = makeNotif({ id: 7, title: "Claim Verified", category: "LOST_FOUND", link_path: "/lost-found" });
    vi.spyOn(notificationService, "listNotifications").mockImplementation(async (params) => {
      if (params?.per_page === 5) return makeResponse([item], { unread_count: 1 });
      return makeResponse([item], { unread_count: 1 });
    });
    const readSpy = vi
      .spyOn(notificationService, "markNotificationRead")
      .mockResolvedValue({ ...item, is_read: true });
    const readAllSpy = vi
      .spyOn(notificationService, "markAllNotificationsRead")
      .mockResolvedValue(1);

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("Claim Verified")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Mark Read" }));
    await waitFor(() => {
      expect(readSpy).toHaveBeenCalledWith(7);
    });

    fireEvent.click(screen.getByRole("button", { name: /Mark All Read/i }));
    await waitFor(() => {
      expect(readAllSpy).toHaveBeenCalledTimes(1);
    });

    // Clicking the notification marks read and navigates to its safe internal link
    fireEvent.click(screen.getByText("Claim Verified"));
    await waitFor(() => {
      expect(readSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText("Lost & Found Page")).toBeInTheDocument();
    });
  });

  it("shows empty filtered state with clear filters, and error state with retry", async () => {
    vi.spyOn(notificationService, "listNotifications").mockImplementation(async (params) => {
      if (params?.per_page === 5) return makeResponse([], { unread_count: 0 });
      if (params?.category === "NOTICE") {
        return makeResponse([], {
          unread_count: 0,
          pagination: { page: 1, per_page: 10, total: 0, total_pages: 0 },
        });
      }
      return makeResponse([], {
        unread_count: 0,
        pagination: { page: 1, per_page: 10, total: 0, total_pages: 0 },
      });
    });

    const { unmount } = renderPage();

    await waitFor(() => {
      expect(screen.getByText("You're all caught up")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Filter by category"), {
      target: { value: "NOTICE" },
    });
    await waitFor(() => {
      expect(screen.getByText("No notifications match your filters")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Clear filters/i }));
    await waitFor(() => {
      expect(screen.getByText("You're all caught up")).toBeInTheDocument();
    });
    unmount();

    // Error & Retry state
    let pageCalls = 0;
    vi.spyOn(notificationService, "listNotifications").mockImplementation(async (params) => {
      if (params?.per_page === 5) return makeResponse([], { unread_count: 0 });
      pageCalls += 1;
      if (pageCalls === 1) throw new Error("Boom");
      return makeResponse([makeNotif({ title: "After Retry" })], { unread_count: 1 });
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Could not load notifications")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() => {
      expect(screen.getByText("After Retry")).toBeInTheDocument();
    });
  });

  it("does not navigate externally when link_path is unsafe", async () => {
    const unsafe = makeNotif({
      id: 12,
      title: "Bad Link Alert",
      link_path: "//evil.example/steal",
      is_read: true,
    });
    vi.spyOn(notificationService, "listNotifications").mockImplementation(async (params) => {
      if (params?.per_page === 5) return makeResponse([], { unread_count: 0 });
      return makeResponse([unsafe], { unread_count: 0 });
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Bad Link Alert")).toBeInTheDocument();
    });
    expect(screen.queryByText("Open")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Bad Link Alert"));
    expect(screen.getByText("Bad Link Alert")).toBeInTheDocument();
  });
});
