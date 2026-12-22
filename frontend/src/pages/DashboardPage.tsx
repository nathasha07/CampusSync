import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Award,
  BookOpen,
  Building2,
  Calendar,
  Car,
  ClipboardCheck,
  FileSpreadsheet,
  GraduationCap,
  Megaphone,
  Package,
  Search,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { fetchDashboardSummary } from "../services/dashboardService";
import { fetchMyReputationSummary } from "../services/reputationService";
import type {
  AdminDashboardSummary,
  FacultyDashboardSummary,
  StudentDashboardSummary,
} from "../types/dashboard";

function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
      <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
        <span>{label}</span>
        <span className="text-indigo-600 dark:text-indigo-400">{icon}</span>
      </div>
      <p className="mt-2 text-2xl font-bold">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{hint}</p>}
    </div>
  );
}

function StudentDashboardView({ data }: { data: StudentDashboardSummary }) {
  const reputationQuery = useQuery({
    queryKey: ["reputation", "me", "summary"],
    queryFn: fetchMyReputationSummary,
    retry: false,
  });
  const rep = reputationQuery.data;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Campus Bulletin"
          value={data.activity.active_bulletins}
          hint="Active notices (Phase 8)"
          icon={<Megaphone className="w-4 h-4" />}
        />
        <StatCard
          label="Upcoming Events"
          value={data.activity.upcoming_events}
          hint="Campus-wide events (Phase 8)"
          icon={<Calendar className="w-4 h-4" />}
        />
        <StatCard
          label="Resource Requests"
          value={data.activity.resource_requests}
          hint="Resource Exchange (Phase 5)"
          icon={<Package className="w-4 h-4" />}
        />
        <StatCard
          label="Service Requests"
          value={data.activity.pending_service_requests}
          hint="Pending HOD approval (Phase 10)"
          icon={<ClipboardCheck className="w-4 h-4" />}
        />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Megaphone className="w-4 h-4 text-indigo-500" />
            Recent Notices &amp; Events
          </h3>
          <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">
            No notices or events published yet. Unified Campus Bulletin will populate this feed in
            Phase 8.
          </p>
        </section>

        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Car className="w-4 h-4 text-indigo-500" />
            Campus Activity Overview
          </h3>
          <ul className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-400">
            <li className="flex justify-between">
              <span className="flex items-center gap-1.5">
                <Search className="w-3.5 h-3.5" /> Lost &amp; Found Updates
              </span>
              <span>{data.activity.lost_found_reports}</span>
            </li>
            <li className="flex justify-between">
              <span className="flex items-center gap-1.5">
                <Car className="w-3.5 h-3.5" /> Ride-Sharing Requests
              </span>
              <span>{data.activity.ride_requests}</span>
            </li>
            <li className="flex justify-between">
              <span className="flex items-center gap-1.5">
                <AlertCircle className="w-3.5 h-3.5" /> Open Complaints
              </span>
              <span>{data.activity.open_complaints}</span>
            </li>
            <li className="flex justify-between">
              <span className="flex items-center gap-1.5">
                <BookOpen className="w-3.5 h-3.5" /> Academic Resources
              </span>
              <span>{data.activity.academic_resources}</span>
            </li>
          </ul>
        </section>
      </div>

      {/* Reputation Summary Card (Phase 14) */}
      <section className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-gradient-to-r from-indigo-50/80 via-white to-violet-50/70 dark:from-indigo-950/50 dark:via-slate-900 dark:to-slate-900 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="rounded-xl bg-indigo-100 dark:bg-indigo-900/60 p-2.5 text-indigo-600 dark:text-indigo-300">
            <Award className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">Reputation &amp; Contributions</h3>
            {reputationQuery.isLoading ? (
              <p className="text-xs text-slate-500 mt-1">Loading contribution summary...</p>
            ) : reputationQuery.isError ? (
              <p className="text-xs text-rose-600 dark:text-rose-400 mt-1">
                Unable to load reputation summary right now.
              </p>
            ) : rep ? (
              <div className="mt-1 space-y-0.5">
                <p className="text-xs text-slate-700 dark:text-slate-300">
                  <span className="font-bold text-base text-indigo-700 dark:text-indigo-300 mr-1">
                    {rep.total_points}
                  </span>
                  points • {rep.active_badge_count} active badge
                  {rep.active_badge_count === 1 ? "" : "s"} • {rep.qualifying_modules.length}/3
                  qualifying modules
                </p>
                {rep.next_milestone && (
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    Next milestone: {rep.next_milestone.name} ({rep.next_milestone.remaining_points}{" "}
                    pts to go)
                  </p>
                )}
              </div>
            ) : null}
          </div>
        </div>
        <Link
          to="/reputation"
          className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700"
        >
          View Contributions
        </Link>
      </section>
    </div>
  );
}

function FacultyDashboardView({ data }: { data: FacultyDashboardSummary }) {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Department Students"
          value={data.department_student_count}
          hint={data.department ? `${data.department.code} Department` : "Unassigned"}
          icon={<GraduationCap className="w-4 h-4" />}
        />
        <StatCard
          label="Published Notices"
          value={data.published_notices}
          hint="Campus Bulletin (Phase 8)"
          icon={<Megaphone className="w-4 h-4" />}
        />
        <StatCard
          label="Published Events"
          value={data.published_events}
          hint="Campus Bulletin (Phase 8)"
          icon={<Calendar className="w-4 h-4" />}
        />
        <StatCard
          label="Active Rides"
          value={data.active_rides}
          hint="Campus Carpooling (Phase 7)"
          icon={<Car className="w-4 h-4" />}
        />
      </div>

      {data.is_hod && data.hod_service_requests && (
        <section className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/50 dark:bg-indigo-950/30 p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                HOD Responsibility
              </span>
              <h3 className="text-base font-semibold mt-0.5">
                Department Service Request Approvals
              </h3>
            </div>
            <span className="text-xs text-slate-600 dark:text-slate-400">
              Scoped to {data.department?.code || "your department"} (Phase 10)
            </span>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-3 text-sm">
            <div className="rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-3">
              <p className="text-xs text-slate-500">Pending Review</p>
              <p className="text-xl font-bold mt-1">{data.hod_service_requests.pending}</p>
            </div>
            <div className="rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-3">
              <p className="text-xs text-slate-500">Approved</p>
              <p className="text-xl font-bold mt-1 text-emerald-600 dark:text-emerald-400">
                {data.hod_service_requests.approved}
              </p>
            </div>
            <div className="rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-3">
              <p className="text-xs text-slate-500">Rejected</p>
              <p className="text-xl font-bold mt-1 text-rose-600 dark:text-rose-400">
                {data.hod_service_requests.rejected}
              </p>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

function AdminDashboardView({ data }: { data: AdminDashboardSummary }) {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Active Students"
          value={data.counts.total_students}
          icon={<GraduationCap className="w-4 h-4" />}
        />
        <StatCard
          label="Active Faculty"
          value={data.counts.total_faculty}
          hint={`${data.counts.total_hods} designated HOD(s)`}
          icon={<Users className="w-4 h-4" />}
        />
        <StatCard
          label="Active Departments"
          value={data.counts.total_departments}
          icon={<Building2 className="w-4 h-4" />}
        />
        <StatCard
          label="Recent Import Batches"
          value={data.recent_imports.length}
          hint="Latest 5 Excel imports"
          icon={<FileSpreadsheet className="w-4 h-4" />}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Department Statistics</h3>
            <Link
              to="/admin/departments"
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
            >
              Manage
            </Link>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-2.5">Code</th>
                <th className="px-4 py-2.5">Department</th>
                <th className="px-4 py-2.5 text-right">Students</th>
                <th className="px-4 py-2.5 text-right">Faculty</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {data.department_stats.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-4 py-4 text-center text-slate-500">
                    No active departments yet.
                  </td>
                </tr>
              ) : (
                data.department_stats.map((d) => (
                  <tr key={d.id}>
                    <td className="px-4 py-2.5 font-semibold">{d.code}</td>
                    <td className="px-4 py-2.5">{d.name}</td>
                    <td className="px-4 py-2.5 text-right">{d.student_count}</td>
                    <td className="px-4 py-2.5 text-right">{d.faculty_count}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>

        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Recent Excel Imports</h3>
            <Link
              to="/admin/imports"
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
            >
              Import Data
            </Link>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">File</th>
                <th className="px-4 py-2.5 text-right">Created</th>
                <th className="px-4 py-2.5 text-right">Skipped</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {data.recent_imports.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-4 py-4 text-center text-slate-500">
                    No Excel imports run yet.
                  </td>
                </tr>
              ) : (
                data.recent_imports.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-2.5 font-semibold">{b.import_type}</td>
                    <td className="px-4 py-2.5 truncate max-w-[160px]">{b.filename}</td>
                    <td className="px-4 py-2.5 text-right text-emerald-600 dark:text-emerald-400">
                      {b.created_count}
                    </td>
                    <td className="px-4 py-2.5 text-right text-amber-600 dark:text-amber-400">
                      {b.skipped_count}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const { data, isLoading, isError } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: fetchDashboardSummary,
  });

  const roleSubtitle = user?.designation
    ? `${user.role} (${user.designation})`
    : user?.role || "";

  return (
    <AppLayout title="Dashboard">
      <div className="space-y-6">
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex rounded-full bg-indigo-50 dark:bg-indigo-950 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:text-indigo-300">
              {roleSubtitle}
            </span>
            <h2 className="mt-1.5 text-xl font-bold">
              Welcome back, {user?.full_name || user?.email}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              {user?.department
                ? `${user.department.name} (${user.department.code})`
                : "CampusSync Centralized Portal"}
              {user?.academic_year ? ` • Year ${user.academic_year}` : ""}
              {user?.semester ? ` • Semester ${user.semester}` : ""}
            </p>
          </div>
          <Link
            to="/profile"
            className="rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-2 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            View / Edit Profile
          </Link>
        </section>

        {isLoading && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            Loading dashboard data...
          </div>
        )}

        {isError && (
          <div className="rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 p-4 text-sm text-rose-700 dark:text-rose-300">
            Could not load dashboard summary. Verify backend connectivity on System Status.
          </div>
        )}

        {data && data.role === "STUDENT" && (
          <StudentDashboardView data={data.summary as StudentDashboardSummary} />
        )}
        {data && data.role === "FACULTY" && (
          <FacultyDashboardView data={data.summary as FacultyDashboardSummary} />
        )}
        {data && data.role === "ADMINISTRATOR" && (
          <AdminDashboardView data={data.summary as AdminDashboardSummary} />
        )}
      </div>
    </AppLayout>
  );
}
