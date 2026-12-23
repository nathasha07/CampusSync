import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, NavLink } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Building2,
  Car,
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
import { listNotifications } from "../services/bulletinService";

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
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: notifData } = useQuery({
    queryKey: ["notifications", "bell"],
    queryFn: () => listNotifications(true),
    enabled: Boolean(user),
    retry: false,
  });
  const unreadCount = notifData?.unread_count || 0;
  const unreadItems = notifData?.notifications || [];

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

            <div className="flex items-center gap-2 relative">
              <button
                type="button"
                onClick={() => setNotifOpen((prev) => !prev)}
                aria-label="Open notifications"
                className="relative rounded-lg border border-slate-200 dark:border-slate-700 p-2 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 rounded-full bg-rose-600 px-1.5 py-0.2 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 top-12 w-72 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-lg p-4 z-30">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold">
                      Notifications {unreadCount > 0 ? `(${unreadCount})` : ""}
                    </span>
                    <Link
                      to="/notifications"
                      onClick={() => setNotifOpen(false)}
                      className="text-[11px] text-indigo-600 dark:text-indigo-400 hover:underline"
                    >
                      View all
                    </Link>
                  </div>
                  {unreadItems.length === 0 ? (
                    <p className="text-xs text-slate-500 dark:text-slate-400 py-4 text-center">
                      No unread notifications.
                    </p>
                  ) : (
                    <ul className="space-y-2 max-h-56 overflow-y-auto text-xs">
                      {unreadItems.slice(0, 5).map((n) => (
                        <li
                          key={n.id}
                          className="rounded-lg bg-slate-50 dark:bg-slate-950 p-2"
                        >
                          <p className="font-semibold">{n.title}</p>
                          <p className="text-slate-500 line-clamp-2 mt-0.5">{n.message}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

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
