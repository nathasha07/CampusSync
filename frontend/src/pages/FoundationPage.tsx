import { useQuery } from "@tanstack/react-query";
import { Activity, Database, Moon, RefreshCw, Server, Sun } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { fetchHealthStatus } from "../services/healthService";

export function FoundationPage() {
  const { theme, toggleTheme } = useTheme();
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealthStatus,
    retry: 1,
  });

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors">
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-indigo-600 dark:text-indigo-400">
              CampusSync
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Smart Campus Resource &amp; Service Management System
            </p>
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-2 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            <span>{theme === "dark" ? "Light" : "Dark"}</span>
          </button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex items-center rounded-full bg-indigo-50 dark:bg-indigo-950 px-2.5 py-0.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
                Phase 1 – Project Foundation
              </span>
              <h2 className="mt-2 text-lg font-semibold">System Connectivity Check</h2>
              <p className="text-sm text-slate-600 dark:text-slate-400">
                Verifies React/Vite frontend to Flask API and database connectivity.
              </p>
            </div>
            <button
              type="button"
              onClick={() => refetch()}
              disabled={isFetching}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${isFetching ? "animate-spin" : ""}`} />
              <span>Recheck</span>
            </button>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-4">
              <div className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-300">
                <Server className="w-4 h-4 text-indigo-500" />
                <span>Backend API (/api/v1/health)</span>
              </div>
              <div className="mt-2 text-sm">
                {isLoading && <p className="text-slate-500">Connecting to Flask API...</p>}
                {isError && (
                  <p className="text-rose-600 dark:text-rose-400">
                    Unavailable ({error instanceof Error ? error.message : "Network error"})
                  </p>
                )}
                {data && (
                  <div className="space-y-1">
                    <p className="font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5">
                      <Activity className="w-4 h-4" />
                      Connected ({data.app} {data.version})
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Status: {data.status}
                    </p>
                  </div>
                )}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-4">
              <div className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-300">
                <Database className="w-4 h-4 text-indigo-500" />
                <span>Database Connection</span>
              </div>
              <div className="mt-2 text-sm">
                {isLoading && <p className="text-slate-500">Checking database...</p>}
                {isError && <p className="text-slate-500">Waiting for backend API.</p>}
                {data && (
                  <div className="space-y-1">
                    <p
                      className={`font-semibold ${
                        data.database.connected
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-amber-600 dark:text-amber-400"
                      }`}
                    >
                      {data.database.connected ? "Connected" : "Not Connected (Degraded)"}
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Dialect: {data.database.dialect}
                      {data.database.error ? ` • Error: ${data.database.error}` : ""}
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
