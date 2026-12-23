import { useEffect, useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Building2,
  Car,
  CheckCheck,
  ClipboardCheck,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Megaphone,
  Menu,
  Moon,
  Package,
  Search,
  Sun,
  UserCircle,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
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

interface AppLayoutProps {
  title: string;
  children: ReactNode;
}

const navClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
    isActive
      ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/80 dark:text-indigo-300"
      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
  }`;

export function AppLayout({ title, children }: AppLayoutProps) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifActionError, setNotifActionError] = useState<string | null>(null);
  const notifContainerRef = useRef<HTMLDivElement | null>(null);

  const {
    data: notifData,
    isLoading: isNotifLoading,
    isError: isNotifError,
    refetch: refetchNotifs,
  } = useQuery({
    queryKey: ["notifications", "bell"],
    queryFn: () => listNotifications({ unread_only: true, page: 1, per_page: 5 }),
    enabled: Boolean(user),
    retry: false,
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });
  const unreadCount = notifData?.unread_count || 0;
  const unreadItems = notifData?.notifications || [];

  const invalidateNotifications = () => {
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const bellReadOne = useMutation({
    mutationFn: (id: number) => markNotificationRead(id),
    onSuccess: invalidateNotifications,
  });

  const bellReadAll = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: () => {
      setNotifActionError(null);
      invalidateNotifications();
    },
    onError: () => {
      setNotifActionError("Could not mark notifications as read. Please try again.");
    },
  });

  useEffect(() => {
    if (!notifOpen) return;

    const handleOutsideClick = (event: MouseEvent) => {
      if (
        notifContainerRef.current &&
        !notifContainerRef.current.contains(event.target as Node)
      ) {
        setNotifOpen(false);
      }
    };

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setNotifOpen(false);
      }
    };

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [notifOpen]);

  const handleOpenBellItem = async (item: NotificationItem) => {
    setNotifActionError(null);
    if (!item.is_read) {
      try {
        await bellReadOne.mutateAsync(item.id);
      } catch {
        setNotifActionError("Could not mark notification as read. Please try again.");
        return;
      }
    }
    setNotifOpen(false);
    if (isSafeInternalPath(item.link_path)) {
      navigate(item.link_path);
    } else {
      navigate("/notifications");
    }
  };

  const badgeLabel = unreadCount > 99 ? "99+" : String(unreadCount);

  const isAdmin = user?.role === "ADMINISTRATOR";

  const sidebarContent = (
    <div className="flex flex-col h-full">
      <div className="px-4 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <Link to="/" className="flex flex-col" onClick={() => setSidebarOpen(false)}>
          <span className="text-lg font-bold tracking-tight text-indigo-600 dark:text-indigo-400">
            CampusSync
          </span>
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            Smart Campus Platform
          </span>
        </Link>
        <button
          type="button"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation menu"
          className="lg:hidden rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        <div>
          <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>
          <div className="space-y-1">
            <NavLink to="/" end className={navClass} onClick={() => setSidebarOpen(false)}>
              <LayoutDashboard className="w-4 h-4" />
              Dashboard
            </NavLink>
            <NavLink to="/bulletin" className={navClass} onClick={() => setSidebarOpen(false)}>
              <Megaphone className="w-4 h-4" />
              Campus Bulletin
            </NavLink>
            <NavLink to="/resources" className={navClass} onClick={() => setSidebarOpen(false)}>
              <Package className="w-4 h-4" />
              Resource Exchange
            </NavLink>
            <NavLink to="/lost-found" className={navClass} onClick={() => setSidebarOpen(false)}>
              <Search className="w-4 h-4" />
              Lost &amp; Found
            </NavLink>
            <NavLink to="/rides" className={navClass} onClick={() => setSidebarOpen(false)}>
              <Car className="w-4 h-4" />
              Ride Sharing
            </NavLink>
            <NavLink to="/complaints" className={navClass} onClick={() => setSidebarOpen(false)}>
              <AlertCircle className="w-4 h-4" />
              Complaints
            </NavLink>
            <NavLink to="/services" className={navClass} onClick={() => setSidebarOpen(false)}>
              <ClipboardCheck className="w-4 h-4" />
              Service Booking
            </NavLink>
            <NavLink
              to="/academic-resources"
              className={navClass}
              onClick={() => setSidebarOpen(false)}
            >
              <BookOpen className="w-4 h-4" />
              Academic Resources
            </NavLink>
            <NavLink
              to="/campus-map"
              className={navClass}
              onClick={() => setSidebarOpen(false)}
            >
              <MapIcon className="w-4 h-4" />
              Campus Map
            </NavLink>
            <NavLink
              to="/reputation"
              className={navClass}
              onClick={() => setSidebarOpen(false)}
            >
              <Award className="w-4 h-4" />
              Reputation
            </NavLink>
            <NavLink to="/profile" className={navClass} onClick={() => setSidebarOpen(false)}>
              <UserCircle className="w-4 h-4" />
              My Profile
            </NavLink>
            <NavLink
              to="/notifications"
              className={navClass}
              onClick={() => setSidebarOpen(false)}
            >
              <Bell className="w-4 h-4" />
              Notifications
            </NavLink>
            <NavLink to="/status" className={navClass} onClick={() => setSidebarOpen(false)}>
              <Activity className="w-4 h-4" />
              System Status
            </NavLink>
          </div>
        </div>

        {isAdmin && (
          <div>
            <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Administration
            </p>
            <div className="space-y-1">
              <NavLink
                to="/admin/departments"
                className={navClass}
                onClick={() => setSidebarOpen(false)}
              >
                <Building2 className="w-4 h-4" />
                Departments
              </NavLink>
              <NavLink
                to="/admin/imports"
                className={navClass}
                onClick={() => setSidebarOpen(false)}
              >
                <FileSpreadsheet className="w-4 h-4" />
                Excel Import
              </NavLink>
              <NavLink
                to="/admin/users"
                className={navClass}
                onClick={() => setSidebarOpen(false)}
              >
                <Users className="w-4 h-4" />
                User Management
              </NavLink>
              <NavLink
                to="/admin/campus-map"
                className={navClass}
                onClick={() => setSidebarOpen(false)}
              >
                <MapIcon className="w-4 h-4" />
                Campus Map Admin
              </NavLink>
              <NavLink
                to="/admin/analytics"
                className={navClass}
                onClick={() => setSidebarOpen(false)}
              >
                <BarChart3 className="w-4 h-4" />
                Analytics
              </NavLink>
              <NavLink
                to="/admin/reputation"
                className={navClass}
                onClick={() => setSidebarOpen(false)}
              >
                <Award className="w-4 h-4" />
                Reputation Admin
              </NavLink>
            </div>
          </div>
        )}
      </nav>

      <div className="p-3 border-t border-slate-200 dark:border-slate-800">
        <div className="rounded-lg bg-slate-50 dark:bg-slate-950 p-3">
          <p className="text-xs font-semibold truncate">{user?.full_name || user?.email}</p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
            {user?.role}
            {user?.designation ? ` • ${user.designation}` : ""}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/50"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-50 w-64 max-w-[80vw] bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur">
          <div className="px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open navigation menu"
                className="lg:hidden rounded-lg border border-slate-200 dark:border-slate-700 p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <Menu className="w-5 h-5" />
              </button>
              <h1 className="text-base sm:text-lg font-semibold truncate">{title}</h1>
            </div>

            <div className="flex items-center gap-2">
              <div ref={notifContainerRef} className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setNotifActionError(null);
                    setNotifOpen((prev) => !prev);
                  }}
                  aria-label={
                    unreadCount > 0
                      ? `Open notifications (${unreadCount} unread)`
                      : "Open notifications"
                  }
                  aria-expanded={notifOpen}
                  aria-haspopup="true"
                  className="relative rounded-lg border border-slate-200 dark:border-slate-700 p-2 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <Bell className="w-4 h-4" />
                  {unreadCount > 0 && (
                    <span
                      data-testid="notification-badge"
                      className="absolute -top-1 -right-1 min-w-[1.1rem] rounded-full bg-rose-600 px-1 py-0.2 text-center text-[10px] font-bold leading-4 text-white"
                    >
                      {badgeLabel}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div
                    role="region"
                    aria-label="Notifications dropdown"
                    className="absolute right-0 top-12 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-lg p-3 z-30"
                  >
                    <div className="flex items-center justify-between gap-2 pb-2 mb-2 border-b border-slate-100 dark:border-slate-800">
                      <span className="text-xs font-semibold">
                        Notifications {unreadCount > 0 ? `(${unreadCount})` : ""}
                      </span>
                      <div className="flex items-center gap-2">
                        {unreadCount > 0 && (
                          <button
                            type="button"
                            onClick={() => bellReadAll.mutate()}
                            disabled={bellReadAll.isPending}
                            className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600 dark:text-slate-300 hover:text-indigo-600 dark:hover:text-indigo-400 disabled:opacity-50"
                          >
                            <CheckCheck className="w-3 h-3" />
                            Mark all read
                          </button>
                        )}
                        <Link
                          to="/notifications"
                          onClick={() => setNotifOpen(false)}
                          className="text-[11px] font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                        >
                          View all
                        </Link>
                      </div>
                    </div>

                    {notifActionError && (
                      <p
                        role="alert"
                        className="mb-2 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-900 px-2.5 py-1.5 text-[11px] text-rose-700 dark:text-rose-300"
                      >
                        {notifActionError}
                      </p>
                    )}

                    {isNotifLoading ? (
                      <p className="text-xs text-slate-500 dark:text-slate-400 py-5 text-center">
                        Loading notifications...
                      </p>
                    ) : isNotifError ? (
                      <div className="py-4 text-center space-y-2">
                        <p className="text-xs text-rose-600 dark:text-rose-400">
                          Could not load notifications.
                        </p>
                        <button
                          type="button"
                          onClick={() => refetchNotifs()}
                          className="rounded-md border border-slate-200 dark:border-slate-700 px-2.5 py-1 text-[11px] font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                        >
                          Retry
                        </button>
                      </div>
                    ) : unreadItems.length === 0 ? (
                      <p className="text-xs text-slate-500 dark:text-slate-400 py-5 text-center">
                        No unread notifications.
                      </p>
                    ) : (
                      <ul className="space-y-1.5 max-h-72 overflow-y-auto text-xs">
                        {unreadItems.slice(0, 5).map((n) => (
                          <li key={n.id}>
                            <button
                              type="button"
                              onClick={() => void handleOpenBellItem(n)}
                              disabled={bellReadOne.isPending}
                              className="w-full text-left rounded-lg bg-slate-50 dark:bg-slate-950 hover:bg-indigo-50/70 dark:hover:bg-indigo-950/40 p-2.5 transition-colors disabled:opacity-60"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-[10px] font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400 truncate">
                                  {formatNotificationCategory(n.category)}
                                </span>
                                {n.created_at && (
                                  <time
                                    dateTime={n.created_at}
                                    className="text-[10px] text-slate-400 shrink-0"
                                  >
                                    {formatNotificationTimestamp(n.created_at)}
                                  </time>
                                )}
                              </div>
                              <p className="font-semibold text-slate-900 dark:text-slate-100 mt-0.5 line-clamp-1">
                                {n.title}
                              </p>
                              <p className="text-slate-500 dark:text-slate-400 line-clamp-2 mt-0.5">
                                {n.message}
                              </p>
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={toggleTheme}
                aria-label="Toggle color theme"
                className="rounded-lg border border-slate-200 dark:border-slate-700 p-2 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              </button>

              <button
                type="button"
                onClick={() => logout()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 dark:bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Sign Out</span>
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 py-6 max-w-6xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
