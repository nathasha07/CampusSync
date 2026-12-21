import { Link, NavLink } from "react-router-dom";
import { Building2, FileSpreadsheet, Home, LogOut, Moon, Sun, Users } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

const navItemClass = ({ isActive }: { isActive: boolean }) =>
  `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
    isActive
      ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
  }`;

export function AdminNavBar() {
  const { logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <header className="border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-6 flex-wrap">
          <Link to="/" className="text-lg font-bold text-indigo-600 dark:text-indigo-400">
            CampusSync Admin
          </Link>
          <nav className="flex items-center gap-1 flex-wrap">
            <NavLink to="/" end className={navItemClass}>
              <Home className="w-4 h-4" />
              Overview
            </NavLink>
            <NavLink to="/admin/departments" className={navItemClass}>
              <Building2 className="w-4 h-4" />
              Departments
            </NavLink>
            <NavLink to="/admin/imports" className={navItemClass}>
              <FileSpreadsheet className="w-4 h-4" />
              Excel Import
            </NavLink>
            <NavLink to="/admin/users" className={navItemClass}>
              <Users className="w-4 h-4" />
              Users
            </NavLink>
          </nav>
        </div>

        <div className="flex items-center gap-2">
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
            Sign Out
          </button>
        </div>
      </div>
    </header>
  );
}
