import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Search, UserPlus, Users } from "lucide-react";
import { AppLayout } from "../../layouts/AppLayout";
import { extractApiErrorMessage } from "../../services/apiClient";
import {
  createSingleUser,
  downloadCredentialReport,
  listDepartments,
  resetAdminUserPassword,
  searchAdminUsers,
  updateAdminUser,
} from "../../services/adminService";
import type { FacultyDesignation, SystemRole } from "../../types/auth";

export function AdminUsersPage() {
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [reportToken, setReportToken] = useState<string | null>(null);

  // Create single user form state
  const [showCreate, setShowCreate] = useState(false);
  const [role, setRole] = useState<SystemRole>("STUDENT");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [deptId, setDeptId] = useState("");
  const [instId, setInstId] = useState("");
  const [admissionYear, setAdmissionYear] = useState("2026");
  const [semester, setSemester] = useState("1");
  const [designation, setDesignation] = useState<FacultyDesignation>("LECTURER");

  const { data: usersData, isLoading } = useQuery({
    queryKey: ["admin-users", q, roleFilter],
    queryFn: () => searchAdminUsers({ q, role: roleFilter }),
  });

  const { data: departments = [] } = useQuery({
    queryKey: ["active-departments"],
    queryFn: () => listDepartments(false),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      createSingleUser({
        email,
        full_name: fullName,
        role,
        department_id: deptId ? Number(deptId) : undefined,
        student_id: role === "STUDENT" ? instId : undefined,
        admission_year: role === "STUDENT" ? Number(admissionYear) : undefined,
        semester: role === "STUDENT" ? Number(semester) : undefined,
        faculty_id: role === "FACULTY" ? instId : undefined,
        designation: role === "FACULTY" ? designation : undefined,
      }),
    onSuccess: (res) => {
      setError(null);
      setReportToken(res.credential_report_token);
      setShowCreate(false);
      setFullName("");
      setEmail("");
      setInstId("");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => setError(extractApiErrorMessage(err, "Failed to create user.")),
  });

  const toggleActiveMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      updateAdminUser(id, { is_active: isActive }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
    onError: (err) => setError(extractApiErrorMessage(err, "Failed to update user.")),
  });

  const resetMutation = useMutation({
    mutationFn: (userId: number) => resetAdminUserPassword(userId),
    onSuccess: (res) => {
      setError(null);
      setReportToken(res.credential_report_token);
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => setError(extractApiErrorMessage(err, "Failed to reset password.")),
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <AppLayout title="User Account Management">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
            <h2 className="text-lg font-bold">Accounts Directory</h2>
          </div>
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <UserPlus className="w-4 h-4" />
            {showCreate ? "Close Form" : "Create Account"}
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/50 px-4 py-2.5 text-sm text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {reportToken && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/40 px-4 py-3 text-sm">
            <span>Temporary credential generated. Download the one-time report now:</span>
            <button
              type="button"
              onClick={async () => {
                await downloadCredentialReport(reportToken);
                setReportToken(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
            >
              <KeyRound className="w-3.5 h-3.5" />
              Download One-Time Credential (.xlsx)
            </button>
          </div>
        )}

        {showCreate && (
          <form
            onSubmit={handleCreate}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm grid gap-3 sm:grid-cols-3"
          >
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as SystemRole)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="STUDENT">STUDENT</option>
              <option value="FACULTY">FACULTY</option>
              <option value="ADMINISTRATOR">ADMINISTRATOR</option>
            </select>
            <input
              type="text"
              required
              placeholder="Full Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <input
              type="email"
              required
              placeholder="Institutional Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />

            {role !== "ADMINISTRATOR" && (
              <>
                <input
                  type="text"
                  required
                  placeholder={role === "STUDENT" ? "Student / Register ID" : "Faculty ID"}
                  value={instId}
                  onChange={(e) => setInstId(e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
                <select
                  required
                  value={deptId}
                  onChange={(e) => setDeptId(e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                >
                  <option value="">Select Department</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </select>
              </>
            )}

            {role === "STUDENT" && (
              <>
                <input
                  type="number"
                  required
                  placeholder="Admission Year"
                  value={admissionYear}
                  onChange={(e) => setAdmissionYear(e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
                <input
                  type="number"
                  min={1}
                  max={12}
                  placeholder="Semester"
                  value={semester}
                  onChange={(e) => setSemester(e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </>
            )}

            {role === "FACULTY" && (
              <select
                value={designation}
                onChange={(e) => setDesignation(e.target.value as FacultyDesignation)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                <option value="LECTURER">LECTURER</option>
                <option value="HOD">HOD</option>
              </select>
            )}

            <div className="sm:col-span-3">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                Create User &amp; Generate Temp Password
              </button>
            </div>
          </form>
        )}

        <div className="flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search by name, email, or institutional ID..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">All Roles</option>
            <option value="STUDENT">STUDENT</option>
            <option value="FACULTY">FACULTY</option>
            <option value="ADMINISTRATOR">ADMINISTRATOR</option>
          </select>
        </div>

        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    Loading users...
                  </td>
                </tr>
              ) : !usersData || usersData.users.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    No matching users found.
                  </td>
                </tr>
              ) : (
                usersData.users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3">
                      <div className="font-medium">{u.full_name || "—"}</div>
                      <div className="text-xs text-slate-500">{u.email}</div>
                    </td>
                    <td className="px-4 py-3 text-xs font-mono">
                      {u.student_id || u.faculty_id || "—"}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <span className="font-semibold">{u.role}</span>
                      {u.designation && (
                        <span className="ml-1 text-indigo-600 dark:text-indigo-400">
                          ({u.designation})
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">{u.department?.code || "—"}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                          u.is_active
                            ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                            : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                        }`}
                      >
                        {u.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right space-x-3 text-xs">
                      <button
                        type="button"
                        onClick={() => resetMutation.mutate(u.id)}
                        className="text-amber-600 dark:text-amber-400 hover:underline"
                      >
                        Reset Password
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          toggleActiveMutation.mutate({ id: u.id, isActive: !u.is_active })
                        }
                        className="text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>
      </div>
    </AppLayout>
  );
}
