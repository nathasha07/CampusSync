import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Building2,
  Car,
  ClipboardCheck,
  GraduationCap,
  Megaphone,
  Package,
  RefreshCw,
  Search,
  Users,
} from "lucide-react";
import {
  AnalyticsKpiCard,
  CHART_COLORS,
  DonutChart,
  GroupedBarChart,
  HorizontalBarChart,
  ScopeBadge,
  StackedBarChart,
  TrendLineChart,
} from "../../components/analytics/AnalyticsCharts";
import { AppLayout } from "../../layouts/AppLayout";
import { extractApiErrorMessage } from "../../services/apiClient";
import {
  fetchAnalyticsComplaints,
  fetchAnalyticsDepartments,
  fetchAnalyticsModules,
  fetchAnalyticsOverview,
  fetchAnalyticsServices,
} from "../../services/analyticsService";
import type { AnalyticsDateParams } from "../../types/analytics";

type PresetKey = "7d" | "30d" | "90d" | "all" | "custom";

function formatLocalIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getPresetRange(preset: Exclude<PresetKey, "custom">): AnalyticsDateParams {
  if (preset === "all") return {};
  const end = new Date();
  const start = new Date();
  const days = preset === "7d" ? 6 : preset === "30d" ? 29 : 89;
  start.setDate(end.getDate() - days);
  return {
    date_from: formatLocalIsoDate(start),
    date_to: formatLocalIsoDate(end),
  };
}

function formatLabel(raw: string): string {
  return raw
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function formatHours(hours: number | null, sampleCount?: number): string {
  if (hours === null) return "—";
  if (sampleCount !== undefined) {
    return `${hours.toFixed(1)} hrs (n=${sampleCount})`;
  }
  return `${hours.toFixed(1)} hrs`;
}

function formatBytes(bytes: number): string {
  if (bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unitIdx = 0;
  while (value >= 1024 && unitIdx < units.length - 1) {
    value /= 1024;
    unitIdx += 1;
  }
  return `${value < 10 && unitIdx > 0 ? value.toFixed(1) : Math.round(value)} ${units[unitIdx]}`;
}

const PRESET_OPTIONS: Array<{ key: Exclude<PresetKey, "custom">; label: string }> = [
  { key: "7d", label: "Last 7 days" },
  { key: "30d", label: "Last 30 days" },
  { key: "90d", label: "Last 90 days" },
  { key: "all", label: "All time" },
];

const STATUS_COLORS: Record<string, string> = {
  RESOLVED: "#10b981",
  APPROVED: "#10b981",
  COMPLETED: "#10b981",
  RETURNED: "#6366f1",
  AVAILABLE: "#10b981",
  ACTIVE: "#10b981",
  PUBLISHED: "#10b981",
  PENDING: "#f59e0b",
  SUBMITTED: "#f59e0b",
  UNDER_REVIEW: "#0ea5e9",
  ASSIGNED: "#6366f1",
  IN_PROGRESS: "#3b82f6",
  CLAIM_PENDING: "#f59e0b",
  OPEN: "#0ea5e9",
  REOPENED: "#f97316",
  DISPUTED: "#f43f5e",
  REJECTED: "#f43f5e",
  CANCELLED: "#94a3b8",
  REMOVED: "#e11d48",
  UNAVAILABLE: "#94a3b8",
  LENT_OUT: "#f59e0b",
  EXPIRED: "#94a3b8",
  ARCHIVED: "#64748b",
  DRAFT: "#cbd5e1",
  FULL: "#8b5cf6",
};

function colorFor(key: string, idx: number): string {
  return STATUS_COLORS[key] || CHART_COLORS[idx % CHART_COLORS.length];
}

function SectionHeader({
  title,
  description,
  icon,
  right,
}: {
  title: string;
  description: string;
  icon: React.ReactNode;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-2.5">
      <div className="flex items-start gap-2.5">
        <span className="mt-0.5 text-indigo-600 dark:text-indigo-400">{icon}</span>
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-slate-100">{title}</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">{description}</p>
        </div>
      </div>
      {right}
    </div>
  );
}

export function AdminAnalyticsPage() {
  const queryClient = useQueryClient();
  const [preset, setPreset] = useState<PresetKey>("30d");
  const [dateFrom, setDateFrom] = useState<string>(() => getPresetRange("30d").date_from || "");
  const [dateTo, setDateTo] = useState<string>(() => getPresetRange("30d").date_to || "");
  const [includeInactiveDepts, setIncludeInactiveDepts] = useState(false);

  const dateRangeError = useMemo(() => {
    if (dateFrom && dateTo && dateFrom > dateTo) {
      return "Start date cannot be after end date.";
    }
    return null;
  }, [dateFrom, dateTo]);

  const dateParams: AnalyticsDateParams = useMemo(
    () => ({
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }),
    [dateFrom, dateTo]
  );

  const enabled = !dateRangeError;
  const staleTime = 60_000;

  const overviewQuery = useQuery({
    queryKey: ["analytics", "overview", dateParams],
    queryFn: () => fetchAnalyticsOverview(dateParams),
    staleTime,
    enabled,
    retry: false,
  });

  const departmentsQuery = useQuery({
    queryKey: ["analytics", "departments", dateParams, includeInactiveDepts],
    queryFn: () =>
      fetchAnalyticsDepartments({ ...dateParams, include_inactive: includeInactiveDepts }),
    staleTime,
    enabled,
    retry: false,
  });

  const complaintsQuery = useQuery({
    queryKey: ["analytics", "complaints", dateParams],
    queryFn: () => fetchAnalyticsComplaints(dateParams),
    staleTime,
    enabled,
    retry: false,
  });

  const servicesQuery = useQuery({
    queryKey: ["analytics", "services", dateParams],
    queryFn: () => fetchAnalyticsServices(dateParams),
    staleTime,
    enabled,
    retry: false,
  });

  const modulesQuery = useQuery({
    queryKey: ["analytics", "modules", dateParams],
    queryFn: () => fetchAnalyticsModules(dateParams),
    staleTime,
    enabled,
    retry: false,
  });

  const isLoadingAny =
    overviewQuery.isLoading ||
    departmentsQuery.isLoading ||
    complaintsQuery.isLoading ||
    servicesQuery.isLoading ||
    modulesQuery.isLoading;

  const isFetchingAny =
    overviewQuery.isFetching ||
    departmentsQuery.isFetching ||
    complaintsQuery.isFetching ||
    servicesQuery.isFetching ||
    modulesQuery.isFetching;

  const firstError =
    overviewQuery.error ||
    departmentsQuery.error ||
    complaintsQuery.error ||
    servicesQuery.error ||
    modulesQuery.error;

  const handlePresetClick = (key: Exclude<PresetKey, "custom">) => {
    const range = getPresetRange(key);
    setPreset(key);
    setDateFrom(range.date_from || "");
    setDateTo(range.date_to || "");
  };

  const handleRefresh = () => {
    queryClient.invalidateQueries({ queryKey: ["analytics"] });
  };

  const ov = overviewQuery.data;
  const dept = departmentsQuery.data;
  const comp = complaintsQuery.data;
  const svc = servicesQuery.data;
  const mods = modulesQuery.data;

  const activePeriodLabel =
    dateFrom || dateTo
      ? `${dateFrom || "Beginning"} to ${dateTo || "Today"}`
      : "All recorded dates";

  return (
    <AppLayout title="Campus Analytics">
      <div className="space-y-8">
        {/* Controls Toolbar */}
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-lg font-bold flex items-center gap-2 text-slate-900 dark:text-slate-100">
                <BarChart3 className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
                Administrator Analytics
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Aggregate campus metrics only — no personal details or student rankings. Period:{" "}
                <span className="font-medium text-slate-700 dark:text-slate-300">
                  {activePeriodLabel}
                </span>
              </p>
            </div>
            <button
              type="button"
              onClick={handleRefresh}
              disabled={isFetchingAny || Boolean(dateRangeError)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isFetchingAny ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Date range presets">
              {PRESET_OPTIONS.map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => handlePresetClick(opt.key)}
                  aria-pressed={preset === opt.key}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    preset === opt.key
                      ? "bg-indigo-600 text-white"
                      : "border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <label className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-400">
                <span>From</span>
                <input
                  type="date"
                  aria-label="Date from"
                  value={dateFrom}
                  onChange={(e) => {
                    setPreset("custom");
                    setDateFrom(e.target.value);
                  }}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs text-slate-900 dark:text-slate-100"
                />
              </label>
              <label className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-400">
                <span>To</span>
                <input
                  type="date"
                  aria-label="Date to"
                  value={dateTo}
                  onChange={(e) => {
                    setPreset("custom");
                    setDateTo(e.target.value);
                  }}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs text-slate-900 dark:text-slate-100"
                />
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-500 dark:text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              <ScopeBadge scope="Current" /> Live snapshot counts &amp; active queues
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ScopeBadge scope="Selected Period" /> Filtered by the chosen date range
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ScopeBadge scope="All-time" /> Cumulative counters not filtered by date
            </span>
          </div>

          {dateRangeError && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
            >
              {dateRangeError}
            </div>
          )}
        </section>

        {firstError && !dateRangeError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50 dark:border-rose-800 dark:bg-rose-950/40 p-4 flex flex-wrap items-center justify-between gap-3"
          >
            <div className="text-sm text-rose-700 dark:text-rose-300">
              {extractApiErrorMessage(firstError, "Failed to load campus analytics.")}
            </div>
            <button
              type="button"
              onClick={handleRefresh}
              className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
            >
              Retry
            </button>
          </div>
        )}

        {isLoadingAny && !ov && !dateRangeError && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-10 text-center text-sm text-slate-500">
            Loading campus analytics...
          </div>
        )}

        {/* A. OVERVIEW */}
        {ov && (
          <section className="space-y-4">
            <SectionHeader
              title="Overview"
              description="Active campus accounts, live operational queues, and observed cross-module trends."
              icon={<BarChart3 className="w-4 h-4" />}
            />

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <AnalyticsKpiCard
                label="Active Students"
                value={ov.users.active_students}
                hint={`${ov.users.inactive_total} inactive account(s) total`}
                scope="Current"
                icon={<GraduationCap className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Active Faculty"
                value={ov.users.active_faculty}
                hint={`${ov.users.active_hods} active HOD(s) • ${ov.users.active_admins} admin(s)`}
                scope="Current"
                icon={<Users className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Active Departments"
                value={ov.users.active_departments}
                hint={`${ov.users.total_departments} total in system`}
                scope="Current"
                icon={<Building2 className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Pending Complaints"
                value={ov.queues.pending_complaints}
                hint="Submitted, review, assigned, in progress, reopened"
                scope="Current"
                icon={<AlertCircle className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Pending Service Requests"
                value={ov.queues.pending_service_requests}
                hint="Awaiting HOD decision"
                scope="Current"
                icon={<ClipboardCheck className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Active Resource Listings"
                value={ov.queues.active_resource_listings}
                hint="Currently available for exchange"
                scope="Current"
                icon={<Package className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Academic Resource Uploads"
                value={ov.academic_resources.uploads_in_range}
                hint={`${ov.academic_resources.active_uploads} currently active • ${ov.academic_resources.all_time_downloads} all-time downloads`}
                scope="Selected Period"
                icon={<BookOpen className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Open Lost & Found Reports"
                value={ov.queues.open_lost_found}
                hint="Open, claim pending, or disputed"
                scope="Current"
                icon={<Search className="w-4 h-4" />}
              />
              <AnalyticsKpiCard
                label="Notification Read Rate"
                value={`${ov.notifications.read_rate_pct.toFixed(1)}%`}
                hint={`${ov.notifications.read} read / ${ov.notifications.total} total`}
                scope="Selected Period"
                icon={<Bell className="w-4 h-4" />}
              />
            </div>

            <TrendLineChart
              title="Cross-Module Activity Trend"
              scope="Selected Period"
              emptyText="No activity recorded in this date range."
              series={[
                {
                  key: "complaints",
                  label: "Complaints",
                  color: "#f43f5e",
                  points: ov.activity_trends.map((p) => ({ date: p.date, value: p.complaints })),
                },
                {
                  key: "service_requests",
                  label: "Services",
                  color: "#4f46e5",
                  points: ov.activity_trends.map((p) => ({
                    date: p.date,
                    value: p.service_requests,
                  })),
                },
                {
                  key: "academic_resources",
                  label: "Academic Uploads",
                  color: "#0ea5e9",
                  points: ov.activity_trends.map((p) => ({
                    date: p.date,
                    value: p.academic_resources,
                  })),
                },
                {
                  key: "contributions",
                  label: "Awarded Contributions",
                  color: "#10b981",
                  points: ov.activity_trends.map((p) => ({
                    date: p.date,
                    value: p.contributions,
                  })),
                },
              ]}
            />
          </section>
        )}

        {/* B. DEPARTMENT ANALYTICS */}
        {dept && (
          <section className="space-y-4">
            <SectionHeader
              title="Department Analytics"
              description="Active students, faculty, HOD coverage, and period-filtered activity by department."
              icon={<Building2 className="w-4 h-4" />}
              right={
                <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400">
                  <input
                    type="checkbox"
                    checked={includeInactiveDepts}
                    onChange={(e) => setIncludeInactiveDepts(e.target.checked)}
                    className="rounded border-slate-300 dark:border-slate-700"
                  />
                  Include inactive departments
                </label>
              }
            />

            <GroupedBarChart
              title="Active Students vs. Faculty by Department"
              primaryLabel="Students"
              secondaryLabel="Faculty"
              scope="Current"
              emptyText="No departments found."
              items={dept.departments.map((d) => ({
                label: d.is_active ? d.code : `${d.code} (Inactive)`,
                primary: d.student_count,
                secondary: d.faculty_count,
              }))}
            />

            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500 uppercase">
                    <tr>
                      <th className="px-4 py-2.5">Code</th>
                      <th className="px-4 py-2.5">Department</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5 text-right">Students</th>
                      <th className="px-4 py-2.5 text-right">Faculty</th>
                      <th className="px-4 py-2.5">Active HOD</th>
                      <th className="px-4 py-2.5 text-right">Complaints</th>
                      <th className="px-4 py-2.5 text-right">Services</th>
                      <th className="px-4 py-2.5 text-right">Academic Uploads</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {dept.departments.length === 0 ? (
                      <tr>
                        <td colSpan={9} className="px-4 py-6 text-center text-slate-500">
                          No departments match the current filter.
                        </td>
                      </tr>
                    ) : (
                      dept.departments.map((d) => (
                        <tr key={d.id}>
                          <td className="px-4 py-2.5 font-semibold">{d.code}</td>
                          <td className="px-4 py-2.5">{d.name}</td>
                          <td className="px-4 py-2.5">
                            <span
                              className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                d.is_active
                                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                                  : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                              }`}
                            >
                              {d.is_active ? "Active" : "Inactive"}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">{d.student_count}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums">{d.faculty_count}</td>
                          <td className="px-4 py-2.5">
                            {d.has_active_hod ? "Yes" : "No"}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {d.complaints_count}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {d.service_requests_count}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {d.academic_resources_count}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                  {dept.departments.length > 0 && (
                    <tfoot className="bg-slate-50 dark:bg-slate-950 font-semibold">
                      <tr>
                        <td className="px-4 py-2.5" colSpan={3}>
                          Totals ({dept.totals.departments} dept
                          {dept.totals.departments === 1 ? "" : "s"})
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {dept.totals.active_students}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {dept.totals.active_faculty}
                        </td>
                        <td className="px-4 py-2.5">{dept.totals.active_hods} HOD(s)</td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {dept.totals.complaints}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {dept.totals.service_requests}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums">
                          {dept.totals.academic_resources}
                        </td>
                      </tr>
                    </tfoot>
                  )}
                </table>
              </div>
              <p className="px-4 py-2 text-[11px] text-slate-500 dark:text-slate-400 border-t border-slate-200 dark:border-slate-800">
                User &amp; HOD columns reflect <strong>Current</strong> active accounts. Activity
                columns reflect the <strong>Selected Period</strong>. Complaint totals here exclude
                unassigned complaints and hidden inactive departments.
              </p>
            </div>
          </section>
        )}

        {/* C. COMPLAINT ANALYTICS */}
        {comp && (
          <section className="space-y-4">
            <SectionHeader
              title="Complaint Analytics"
              description="Category, status, department backlog, reopen count, and resolution turnaround."
              icon={<AlertCircle className="w-4 h-4" />}
              right={<ScopeBadge scope="Selected Period" />}
            />

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <AnalyticsKpiCard label="Total Complaints" value={comp.total} scope="Selected Period" />
              <AnalyticsKpiCard label="Open / Active" value={comp.open_count} scope="Selected Period" />
              <AnalyticsKpiCard
                label="Resolved"
                value={comp.resolved_count}
                hint={`${comp.resolution_rate_pct.toFixed(1)}% resolution rate`}
                scope="Selected Period"
              />
              <AnalyticsKpiCard
                label="Reopened"
                value={comp.reopened_count}
                hint={`${comp.unassigned_count} unassigned`}
                scope="Selected Period"
              />
              <AnalyticsKpiCard
                label="Avg Resolution Time"
                value={formatHours(comp.avg_resolution_hours)}
                hint={`${comp.resolution_sample_count} resolved sample(s)`}
                scope="Selected Period"
              />
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <HorizontalBarChart
                title="Complaints by Category"
                scope="Selected Period"
                showShare
                items={comp.by_category.map((i, idx) => ({
                  label: formatLabel(i.category),
                  value: i.count,
                  color: CHART_COLORS[idx % CHART_COLORS.length],
                }))}
              />
              <DonutChart
                title="Complaint Status Distribution"
                centerLabel="Complaints"
                scope="Selected Period"
                segments={comp.by_status.map((i, idx) => ({
                  label: formatLabel(i.status),
                  value: i.count,
                  color: colorFor(i.status, idx),
                }))}
              />
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <HorizontalBarChart
                title="Complaints by Assigned Department"
                scope="Selected Period"
                items={comp.by_department.map((d) => ({
                  label: `${d.code} — ${d.name}`,
                  value: d.count,
                }))}
              />
              <TrendLineChart
                title="Complaint Activity Trend"
                scope="Selected Period"
                series={[
                  {
                    key: "complaints",
                    label: "Complaints",
                    color: "#f43f5e",
                    points: comp.trends.map((p) => ({ date: p.date, value: p.count })),
                  },
                ]}
              />
            </div>
          </section>
        )}

        {/* D. CAMPUS SERVICE BOOKING */}
        {svc && (
          <section className="space-y-4">
            <SectionHeader
              title="Campus Service Booking"
              description="Request statuses, approval/rejection/cancellation rates, turnaround, and demand."
              icon={<ClipboardCheck className="w-4 h-4" />}
              right={<ScopeBadge scope="Selected Period" />}
            />

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <AnalyticsKpiCard label="Total Requests" value={svc.total} scope="Selected Period" />
              <AnalyticsKpiCard
                label="Approval Rate"
                value={`${svc.rates.approval_rate_pct.toFixed(1)}%`}
                scope="Selected Period"
              />
              <AnalyticsKpiCard
                label="Rejection Rate"
                value={`${svc.rates.rejection_rate_pct.toFixed(1)}%`}
                hint={`${svc.rates.cancellation_rate_pct.toFixed(1)}% cancelled`}
                scope="Selected Period"
              />
              <AnalyticsKpiCard
                label="Avg Decision Turnaround"
                value={formatHours(svc.avg_decision_hours)}
                hint={`${svc.decision_sample_count} decided sample(s)`}
                scope="Selected Period"
              />
              <AnalyticsKpiCard
                label="Service Catalogue"
                value={`${svc.catalogue.active_services}`}
                hint={`${svc.catalogue.inactive_services} inactive`}
                scope="Current"
              />
            </div>

            <StackedBarChart
              title="Service Request Status Distribution"
              scope="Selected Period"
              segments={svc.by_status.map((i, idx) => ({
                label: formatLabel(i.status),
                value: i.count,
                color: colorFor(i.status, idx),
              }))}
            />

            <div className="grid gap-4 lg:grid-cols-2">
              <HorizontalBarChart
                title="Most Requested Services"
                scope="Selected Period"
                emptyText="No service requests recorded in this period."
                items={svc.top_services.map((s) => ({
                  label: s.name,
                  value: s.request_count,
                  hint: formatLabel(s.category),
                }))}
              />
              <HorizontalBarChart
                title="Requests by Service Category"
                scope="Selected Period"
                showShare
                items={svc.by_category.map((c) => ({
                  label: formatLabel(c.category),
                  value: c.request_count,
                }))}
              />
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <HorizontalBarChart
                title="Service Requests by Department"
                scope="Selected Period"
                items={svc.by_department.map((d) => ({
                  label: `${d.code} — ${d.name}`,
                  value: d.count,
                }))}
              />
              <TrendLineChart
                title="Service Request Trend"
                scope="Selected Period"
                series={[
                  {
                    key: "services",
                    label: "Service Requests",
                    color: "#4f46e5",
                    points: svc.trends.map((p) => ({ date: p.date, value: p.count })),
                  },
                ]}
              />
            </div>
          </section>
        )}

        {/* E. MODULE ANALYTICS */}
        {mods && (
          <section className="space-y-6">
            <SectionHeader
              title="Module Analytics"
              description="Usage breakdowns across Resource Exchange, Academic Resources, Lost & Found, Rides, Bulletin, Notifications, and Aggregate Reputation."
              icon={<Package className="w-4 h-4" />}
            />

            {/* Resource Exchange */}
            <div className="grid gap-4 lg:grid-cols-2">
              <HorizontalBarChart
                title="Resource Exchange — Listings by Preference"
                scope="Selected Period"
                items={mods.resource_exchange.by_preference.map((p) => ({
                  label: formatLabel(p.preference),
                  value: p.count,
                }))}
              />
              <StackedBarChart
                title={`Resource Exchange — Requests (${mods.resource_exchange.total_requests}) & Reports (${mods.resource_exchange.open_reports} open)`}
                scope="Selected Period"
                segments={mods.resource_exchange.by_request_status.map((s, idx) => ({
                  label: formatLabel(s.status),
                  value: s.count,
                  color: colorFor(s.status, idx),
                }))}
              />
            </div>

            <StackedBarChart
              title={`Resource Exchange — Listing Statuses (${mods.resource_exchange.total_listings} total)`}
              scope="Selected Period"
              segments={mods.resource_exchange.by_listing_status.map((s, idx) => ({
                label: formatLabel(s.status),
                value: s.count,
                color: colorFor(s.status, idx),
              }))}
            />

            {/* Academic Resources */}
            <div className="space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-800 dark:text-slate-200">
                <BookOpen className="w-4 h-4 text-indigo-500" />
                Academic Resources
              </h3>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <AnalyticsKpiCard
                  label="Uploads"
                  value={mods.academic_resources.total_uploads}
                  hint={`${mods.academic_resources.active_uploads} active • ${mods.academic_resources.removed_uploads} removed`}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Verified Uploads"
                  value={mods.academic_resources.verified_count}
                  hint={`${mods.academic_resources.verification_rate_pct.toFixed(1)}% of all uploads in period (active + removed)`}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="All-time Downloads"
                  value={mods.academic_resources.all_time_downloads.toLocaleString()}
                  hint="Cumulative counter (no date history)"
                  scope="All-time"
                />
                <AnalyticsKpiCard
                  label="All-time Storage"
                  value={formatBytes(mods.academic_resources.total_storage_bytes)}
                  hint={`Includes removed files • ${mods.academic_resources.open_reports} open report(s)`}
                  scope="All-time"
                />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <HorizontalBarChart
                  title="Academic Resources by Type"
                  scope="Selected Period"
                  items={mods.academic_resources.by_type.map((t) => ({
                    label: formatLabel(t.resource_type),
                    value: t.count,
                  }))}
                />
                <HorizontalBarChart
                  title="Academic Resources by File Format"
                  scope="Selected Period"
                  items={mods.academic_resources.by_extension.map((e) => ({
                    label: e.extension.toUpperCase(),
                    value: e.count,
                  }))}
                />
              </div>
            </div>

            {/* Lost & Found */}
            <div className="space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-800 dark:text-slate-200">
                <Search className="w-4 h-4 text-indigo-500" />
                Lost &amp; Found
              </h3>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <AnalyticsKpiCard
                  label="Total Reports"
                  value={mods.lost_found.total_items}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Resolution Rate"
                  value={`${mods.lost_found.resolution_rate_pct.toFixed(1)}%`}
                  hint={`${mods.lost_found.resolved_count} resolved`}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Avg Resolution Time"
                  value={formatHours(
                    mods.lost_found.avg_resolution_hours,
                    mods.lost_found.resolution_sample_count
                  )}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Suspicious Claims"
                  value={mods.lost_found.suspicious_claims_count}
                  hint={`${mods.lost_found.total_claims} total claim(s)`}
                  scope="Selected Period"
                />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <DonutChart
                  title="Lost vs. Found Reports"
                  centerLabel="Reports"
                  scope="Selected Period"
                  segments={mods.lost_found.by_type.map((t, idx) => ({
                    label: formatLabel(t.report_type),
                    value: t.count,
                    color: idx === 0 ? "#f43f5e" : "#10b981",
                  }))}
                />
                <HorizontalBarChart
                  title="Lost & Found by Category"
                  scope="Selected Period"
                  items={mods.lost_found.by_category.map((c) => ({
                    label: formatLabel(c.category),
                    value: c.count,
                  }))}
                />
              </div>
            </div>

            {/* Ride Sharing */}
            <div className="space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-800 dark:text-slate-200">
                <Car className="w-4 h-4 text-indigo-500" />
                Ride Sharing
              </h3>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <AnalyticsKpiCard
                  label="Total Rides"
                  value={mods.ride_sharing.total_rides}
                  hint={`${mods.ride_sharing.total_requests} seat request(s)`}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Seat Utilization"
                  value={`${mods.ride_sharing.seat_utilization_pct.toFixed(1)}%`}
                  hint={`${mods.ride_sharing.seats_booked}/${mods.ride_sharing.total_seats} seats (excl. cancelled/removed)`}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Verified Routes"
                  value={`${mods.ride_sharing.verified_routes_pct.toFixed(1)}%`}
                  hint={`${mods.ride_sharing.verified_routes_count} of all ${mods.ride_sharing.total_rides} rides in period`}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Seat Requests"
                  value={mods.ride_sharing.total_requests}
                  scope="Selected Period"
                />
              </div>
              <StackedBarChart
                title="Ride Statuses"
                scope="Selected Period"
                segments={mods.ride_sharing.by_status.map((s, idx) => ({
                  label: formatLabel(s.status),
                  value: s.count,
                  color: colorFor(s.status, idx),
                }))}
              />
            </div>

            {/* Campus Bulletin & Notifications */}
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="space-y-3">
                <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-800 dark:text-slate-200">
                  <Megaphone className="w-4 h-4 text-indigo-500" />
                  Campus Bulletin
                </h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <AnalyticsKpiCard
                    label="Posts"
                    value={mods.bulletins.total}
                    hint={`${mods.bulletins.pinned_notices} pinned notice(s)`}
                    scope="Selected Period"
                  />
                  <AnalyticsKpiCard
                    label="Recorded Reads"
                    value={mods.bulletins.recorded_reads}
                    hint="Filtered by read date"
                    scope="Selected Period"
                  />
                  <AnalyticsKpiCard
                    label="Unique Readers"
                    value={mods.bulletins.unique_readers}
                    hint="Filtered by read date"
                    scope="Selected Period"
                  />
                </div>
                <DonutChart
                  title="Bulletins by Type"
                  centerLabel="Posts"
                  scope="Selected Period"
                  segments={mods.bulletins.by_type.map((t, idx) => ({
                    label: formatLabel(t.content_type),
                    value: t.count,
                    color: CHART_COLORS[idx % CHART_COLORS.length],
                  }))}
                />
              </div>

              <div className="space-y-3">
                <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-800 dark:text-slate-200">
                  <Bell className="w-4 h-4 text-indigo-500" />
                  Notifications
                </h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <AnalyticsKpiCard
                    label="Total"
                    value={mods.notifications.total}
                    hint={`${mods.notifications.unread} unread`}
                    scope="Selected Period"
                  />
                  <AnalyticsKpiCard
                    label="Read Rate"
                    value={`${mods.notifications.read_rate_pct.toFixed(1)}%`}
                    hint={`${mods.notifications.read} read`}
                    scope="Selected Period"
                  />
                  <AnalyticsKpiCard
                    label="Avg Time to Read"
                    value={formatHours(mods.notifications.avg_read_hours)}
                    scope="Selected Period"
                  />
                </div>
                <HorizontalBarChart
                  title="Notification Read Rate by Category"
                  scope="Selected Period"
                  valueSuffix="%"
                  items={mods.notifications.by_category.map((c) => ({
                    label: formatLabel(c.category),
                    value: c.read_rate_pct,
                    hint: `${c.read} read / ${c.total} total`,
                  }))}
                />
              </div>
            </div>

            {/* Aggregate Reputation Summary (STRICTLY NO LEADERBOARD) */}
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-800 dark:text-slate-200">
                  <Award className="w-4 h-4 text-indigo-500" />
                  Aggregate Reputation Summary
                </h3>
                <span className="text-[11px] text-slate-500 dark:text-slate-400">
                  Aggregate data only — no individual student rankings or leaderboards.
                </span>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <AnalyticsKpiCard
                  label="Awarded Events"
                  value={mods.reputation.awarded_events}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Revoked Events"
                  value={mods.reputation.revoked_events}
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Total Active Points"
                  value={mods.reputation.total_awarded_points}
                  hint="Excludes revoked events"
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Contributing Students"
                  value={mods.reputation.contributing_students_count}
                  hint="Distinct count only"
                  scope="Selected Period"
                />
                <AnalyticsKpiCard
                  label="Active Badges"
                  value={mods.reputation.active_badges_count}
                  scope="Current"
                />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <HorizontalBarChart
                  title="Awarded Points by Module"
                  scope="Selected Period"
                  valueSuffix=" pts"
                  items={mods.reputation.by_module.map((m) => ({
                    label: formatLabel(m.module),
                    value: m.points,
                    hint: `${m.events} awarded event(s)`,
                  }))}
                />
                <HorizontalBarChart
                  title="Badge History Transitions"
                  scope="Selected Period"
                  items={mods.reputation.badge_history_by_action.map((b, idx) => ({
                    label: formatLabel(b.action),
                    value: b.count,
                    color: CHART_COLORS[idx % CHART_COLORS.length],
                  }))}
                />
              </div>
            </div>
          </section>
        )}
      </div>
    </AppLayout>
  );
}
