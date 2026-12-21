import { Link } from "react-router-dom";
import { Building2, FileSpreadsheet, LogOut, Moon, Shield, Sun, Users } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

export function AuthPreviewPage() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  if (!user) return null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-indigo-600 dark:text-indigo-400">CampusSync</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Authenticated Session (Phase 2 Foundation)
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/status"
              className="rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-2 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              System Status
            </Link>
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
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 dark:bg-slate-800 px-3 py-2 text-xs font-medium text-white hover:bg-slate-700"
            >
              <LogOut className="w-3.5 h-3.5" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8">
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400 mb-2">
            <Shield className="w-5 h-5" />
            <span className="text-xs font-semibold uppercase tracking-wider">
              {user.role}
              {user.designation ? ` • ${user.designation}` : ""}
            </span>
          </div>
          <h2 className="text-xl font-semibold">
            Welcome, {user.full_name || user.email}
          </h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Authentication and role-based access control are active. Full role-specific dashboards
            and admin user management will be added in Phases 3 and 4.
          </p>

          <dl className="mt-6 grid gap-3 sm:grid-cols-2 text-sm">
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
              <dt className="text-xs text-slate-500 dark:text-slate-400">Institutional Email</dt>
              <dd className="font-medium mt-0.5">{user.email}</dd>
            </div>
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
              <dt className="text-xs text-slate-500 dark:text-slate-400">Department</dt>
              <dd className="font-medium mt-0.5">
                {user.department ? `${user.department.name} (${user.department.code})` : "N/A"}
              </dd>
            </div>
          </dl>

          <div className="mt-4">
            <Link
              to="/change-password"
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
            >
              Change password
            </Link>
          </div>
        </section>

        {user.role === "ADMINISTRATOR" && (
          <section className="mt-6 grid gap-4 sm:grid-cols-3">
            <Link
              to="/admin/departments"
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm hover:border-indigo-400 transition-colors"
            >
              <Building2 className="w-5 h-5 text-indigo-600 dark:text-indigo-400 mb-2" />
              <h3 className="font-semibold text-sm">Departments</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Create and manage academic departments.
              </p>
            </Link>
            <Link
              to="/admin/imports"
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm hover:border-indigo-400 transition-colors"
            >
              <FileSpreadsheet className="w-5 h-5 text-indigo-600 dark:text-indigo-400 mb-2" />
              <h3 className="font-semibold text-sm">Excel Bulk Import</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Import students, faculty, and departments with column mapping.
              </p>
            </Link>
            <Link
              to="/admin/users"
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm hover:border-indigo-400 transition-colors"
            >
              <Users className="w-5 h-5 text-indigo-600 dark:text-indigo-400 mb-2" />
              <h3 className="font-semibold text-sm">User Management</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Search accounts, toggle status, and reset temporary passwords.
              </p>
            </Link>
          </section>
        )}
      </main>
    </div>
  );
}
