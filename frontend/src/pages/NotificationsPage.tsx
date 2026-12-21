import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { AppLayout } from "../layouts/AppLayout";
import {
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../services/bulletinService";

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<"all" | "unread">("all");

  const { data, isLoading } = useQuery({
    queryKey: ["notifications", filter],
    queryFn: () => listNotifications(filter === "unread"),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const readOne = useMutation({
    mutationFn: (id: number) => markNotificationRead(id),
    onSuccess: invalidate,
  });

  const readAll = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: invalidate,
  });

  const notifications = data?.notifications || [];
  const unreadCount = data?.unread_count || 0;

  return (
    <AppLayout title="Notifications">
      <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <Bell className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
            <h2 className="text-base font-semibold">
              Notification Center {unreadCount > 0 ? `(${unreadCount} unread)` : ""}
            </h2>
          </div>
          <div className="flex flex-wrap gap-2 text-xs">
            <button
              type="button"
              onClick={() => setFilter("all")}
              className={`rounded-lg px-3 py-1.5 font-medium ${
                filter === "all"
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-200 dark:border-slate-700"
              }`}
            >
              All
            </button>
            <button
              type="button"
              onClick={() => setFilter("unread")}
              className={`rounded-lg px-3 py-1.5 font-medium ${
                filter === "unread"
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-200 dark:border-slate-700"
              }`}
            >
              Unread
            </button>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => readAll.mutate()}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-1.5 font-medium"
              >
                <CheckCheck className="w-3.5 h-3.5" /> Mark All Read
              </button>
            )}
          </div>
        </div>

        {isLoading ? (
          <p className="text-sm text-slate-500 py-8 text-center">Loading notifications...</p>
        ) : notifications.length === 0 ? (
          <div className="py-12 text-center space-y-2">
            <Bell className="w-8 h-8 mx-auto text-slate-300 dark:text-slate-700" />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
              You&apos;re all caught up
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
              Alerts for important Campus Bulletin notices, events, complaints, and HOD service
              booking updates appear here.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-slate-200 dark:divide-slate-800">
            {notifications.map((n) => (
              <li
                key={n.id}
                className={`py-3 flex flex-wrap items-center justify-between gap-3 ${
                  n.is_read ? "opacity-75" : ""
                }`}
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    {!n.is_read && <span className="w-2 h-2 rounded-full bg-indigo-600" />}
                    <span className="text-sm font-semibold">{n.title}</span>
                    <span className="text-[10px] font-semibold uppercase text-slate-400">
                      {n.category}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-400">{n.message}</p>
                </div>
                <div className="flex items-center gap-2 text-xs">
                  {n.link_path && (
                    <Link
                      to={n.link_path}
                      className="text-indigo-600 dark:text-indigo-400 hover:underline"
                    >
                      Open
                    </Link>
                  )}
                  {!n.is_read && (
                    <button
                      type="button"
                      onClick={() => readOne.mutate(n.id)}
                      className="rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1"
                    >
                      Mark Read
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </AppLayout>
  );
}
