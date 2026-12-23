import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bell,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { AppLayout } from "../layouts/AppLayout";
import {
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../services/notificationService";
import type { NotificationItem } from "../types/notification";
import {
  formatNotificationCategory,
  formatNotificationTimestamp,
  isSafeInternalPath,
} from "../utils/notifications";

const PER_PAGE = 10;

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [category, setCategory] = useState<string>("");
  const [page, setPage] = useState(1);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pendingId, setPendingId] = useState<number | null>(null);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["notifications", "page", filter, category, page],
    queryFn: () =>
      listNotifications({
        unread_only: filter === "unread",
        category: category || undefined,
        page,
        per_page: PER_PAGE,
      }),
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });

  const notifications = data?.notifications || [];
  const unreadCount = data?.unread_count || 0;
  const pagination = data?.pagination || {
    page,
    per_page: PER_PAGE,
    total: 0,
    total_pages: 0,
  };

  // Clamp page back if marking the last unread item on a later page empties it.
  useEffect(() => {
    if (pagination.total_pages > 0 && page > pagination.total_pages) {
      setPage(pagination.total_pages);
    }
  }, [pagination.total_pages, page]);

  const categoryOptions = useMemo(() => {
    const set = new Set<string>(data?.categories || []);
    if (category) set.add(category);
    return Array.from(set).sort();
  }, [data?.categories, category]);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const readOne = useMutation({
    mutationFn: (id: number) => markNotificationRead(id),
    onMutate: (id) => {
      setActionError(null);
      setPendingId(id);
    },
    onSuccess: invalidate,
    onError: () => {
      setActionError("Could not mark the notification as read. Please try again.");
    },
    onSettled: () => setPendingId(null),
  });

  const readAll = useMutation({
    mutationFn: markAllNotificationsRead,
    onMutate: () => setActionError(null),
    onSuccess: invalidate,
    onError: () => {
      setActionError("Could not mark all notifications as read. Please try again.");
    },
  });

  const handleFilterChange = (next: "all" | "unread") => {
    setFilter(next);
    setPage(1);
  };

  const handleCategoryChange = (next: string) => {
    setCategory(next);
    setPage(1);
  };

  const handleClearFilters = () => {
    setFilter("all");
    setCategory("");
    setPage(1);
  };

  const handleOpenNotification = async (item: NotificationItem) => {
    setActionError(null);
    if (!item.is_read) {
      try {
        await readOne.mutateAsync(item.id);
      } catch {
        return;
      }
    }
    if (isSafeInternalPath(item.link_path)) {
      navigate(item.link_path);
    }
  };

  const isFiltered = filter === "unread" || Boolean(category);

  return (
    <AppLayout title="Notifications">
      <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 sm:p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2 min-w-0">
            <Bell className="w-5 h-5 text-indigo-600 dark:text-indigo-400 shrink-0" />
            <h2 className="text-base font-semibold truncate">
              Notification Center {unreadCount > 0 ? `(${unreadCount} unread)` : ""}
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <div
              role="group"
              aria-label="Read status filter"
              className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5"
            >
              <button
                type="button"
                onClick={() => handleFilterChange("all")}
                aria-pressed={filter === "all"}
                className={`rounded-md px-3 py-1 font-medium transition-colors ${
                  filter === "all"
                    ? "bg-indigo-600 text-white"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                All
              </button>
              <button
                type="button"
                onClick={() => handleFilterChange("unread")}
                aria-pressed={filter === "unread"}
                className={`rounded-md px-3 py-1 font-medium transition-colors ${
                  filter === "unread"
                    ? "bg-indigo-600 text-white"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                Unread
              </button>
            </div>

            <select
              aria-label="Filter by category"
              value={category}
              onChange={(e) => handleCategoryChange(e.target.value)}
              className="rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="">All categories</option>
              {categoryOptions.map((cat) => (
                <option key={cat} value={cat}>
                  {formatNotificationCategory(cat)}
                </option>
              ))}
            </select>

            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => readAll.mutate()}
                disabled={readAll.isPending}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-1.5 font-medium hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                {readAll.isPending ? "Marking..." : "Mark All Read"}
              </button>
            )}
          </div>
        </div>

        {actionError && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-lg border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 px-3 py-2 text-xs text-rose-700 dark:text-rose-300"
          >
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{actionError}</span>
          </div>
        )}

        {isLoading ? (
          <div className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">
            Loading notifications...
          </div>
        ) : isError ? (
          <div className="py-12 text-center space-y-3">
            <AlertTriangle className="w-8 h-8 mx-auto text-rose-500" />
            <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
              Could not load notifications
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Please check your connection and try again.
            </p>
            <button
              type="button"
              onClick={() => refetch()}
              className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
            >
              Retry
            </button>
          </div>
        ) : notifications.length === 0 ? (
          <div className="py-12 text-center space-y-2">
            <Bell className="w-8 h-8 mx-auto text-slate-300 dark:text-slate-700" />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
              {isFiltered
                ? "No notifications match your filters"
                : "You're all caught up"}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
              {isFiltered
                ? "Try switching back to All or clearing the category filter to view older alerts."
                : "Updates from Campus Bulletin, Resource Exchange, Lost & Found, Ride Sharing, Complaints, Service Booking, and Reputation appear here."}
            </p>
            {isFiltered && (
              <button
                type="button"
                onClick={handleClearFilters}
                className="mt-2 rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          <>
            <ul className="divide-y divide-slate-200 dark:divide-slate-800">
              {notifications.map((n) => {
                const hasSafeLink = isSafeInternalPath(n.link_path);
                const fullDate = n.created_at
                  ? new Date(n.created_at).toLocaleString()
                  : undefined;

                return (
                  <li
                    key={n.id}
                    className={`py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 ${
                      n.is_read ? "opacity-80" : ""
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => void handleOpenNotification(n)}
                      disabled={pendingId === n.id}
                      className="flex-1 min-w-0 text-left rounded-lg p-1.5 -m-1.5 hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors disabled:opacity-60"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        {!n.is_read && (
                          <span
                            aria-hidden="true"
                            className="w-2 h-2 rounded-full bg-indigo-600 shrink-0"
                          />
                        )}
                        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                          {n.title}
                        </span>
                        <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                          {formatNotificationCategory(n.category)}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            n.is_read
                              ? "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                              : "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300"
                          }`}
                        >
                          {n.is_read ? "Read" : "Unread"}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                        {n.message}
                      </p>
                      <div className="flex flex-wrap items-center gap-3 mt-1.5 text-[11px] text-slate-400">
                        {n.created_at && (
                          <time dateTime={n.created_at} title={fullDate}>
                            {formatNotificationTimestamp(n.created_at)}
                          </time>
                        )}
                        {hasSafeLink && (
                          <span className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 font-medium">
                            Open <ExternalLink className="w-3 h-3" />
                          </span>
                        )}
                      </div>
                    </button>

                    <div className="flex items-center gap-2 text-xs shrink-0">
                      {!n.is_read && (
                        <button
                          type="button"
                          onClick={() => readOne.mutate(n.id)}
                          disabled={pendingId === n.id}
                          className="rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1 font-medium hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50"
                        >
                          {pendingId === n.id ? "Saving..." : "Mark Read"}
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>

            {pagination.total_pages > 1 && (
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pt-4 border-t border-slate-200 dark:border-slate-800 text-xs">
                <p className="text-slate-500 dark:text-slate-400">
                  Page {pagination.page} of {pagination.total_pages} ({pagination.total} total)
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                    disabled={pagination.page <= 1}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-1.5 font-medium hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                    Previous
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setPage((prev) => Math.min(pagination.total_pages, prev + 1))
                    }
                    disabled={pagination.page >= pagination.total_pages}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-1.5 font-medium hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40"
                  >
                    Next
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </section>
    </AppLayout>
  );
}
