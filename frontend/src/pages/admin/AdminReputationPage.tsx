import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Award,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Plus,
  RotateCcw,
  Search,
  Undo2,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { AppLayout } from "../../layouts/AppLayout";
import { searchAdminUsers } from "../../services/adminService";
import { extractApiErrorMessage } from "../../services/apiClient";
import {
  fetchAdminContributions,
  fetchReputationRules,
  grantManualAward,
  reinstateContribution,
  revokeContribution,
} from "../../services/reputationService";
import type { AuthUser } from "../../types/auth";
import {
  MODULE_LABELS,
  SOURCE_TYPE_LABELS,
  type AdminContributionEvent,
  type ContributionModule,
  type SourceEntityType,
} from "../../types/reputation";

function formatDateTime(iso: string | null): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function AdminReputationPage() {
  const queryClient = useQueryClient();

  // Ledger filters
  const [searchQ, setSearchQ] = useState("");
  const [filterUserId, setFilterUserId] = useState("");
  const [moduleFilter, setModuleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("AWARDED");
  const [ruleFilter, setRuleFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);

  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Manual award modal
  const [showManualModal, setShowManualModal] = useState(false);
  const [studentQuery, setStudentQuery] = useState("");
  const [selectedStudent, setSelectedStudent] = useState<AuthUser | null>(null);
  const [awardPoints, setAwardPoints] = useState("");
  const [awardSummary, setAwardSummary] = useState("");
  const [awardReason, setAwardReason] = useState("");

  // Revoke / reinstate modal
  const [actionTarget, setActionTarget] = useState<{
    event: AdminContributionEvent;
    mode: "revoke" | "reinstate";
  } | null>(null);
  const [actionReason, setActionReason] = useState("");

  const rulesQuery = useQuery({
    queryKey: ["reputation", "rules"],
    queryFn: fetchReputationRules,
  });

  const manualRule = rulesQuery.data?.rules.find((r) => r.code === "ADMIN_MANUAL_AWARD");
  const manualMin = manualRule?.min_points ?? null;
  const manualMax = manualRule?.max_points ?? null;

  const ledgerQuery = useQuery({
    queryKey: [
      "reputation",
      "admin",
      "contributions",
      searchQ,
      filterUserId,
      moduleFilter,
      statusFilter,
      ruleFilter,
      sourceFilter,
      dateFrom,
      dateTo,
      page,
    ],
    queryFn: () =>
      fetchAdminContributions({
        q: searchQ,
        user_id: filterUserId,
        module: moduleFilter,
        status: statusFilter,
        rule_code: ruleFilter,
        source_entity_type: sourceFilter,
        date_from: dateFrom,
        date_to: dateTo,
        page,
        per_page: 20,
      }),
  });

  const studentSearchQuery = useQuery({
    queryKey: ["admin", "students", "picker", studentQuery],
    queryFn: () =>
      searchAdminUsers({
        q: studentQuery.trim(),
        role: "STUDENT",
        is_active: "true",
        page: 1,
      }),
    enabled: showManualModal && studentQuery.trim().length > 0,
  });

  const invalidateLedger = () => {
    queryClient.invalidateQueries({ queryKey: ["reputation"] });
  };

  const awardMutation = useMutation({
    mutationFn: () =>
      grantManualAward({
        user_id: selectedStudent!.id,
        points: Number(awardPoints),
        summary: awardSummary.trim(),
        reason: awardReason.trim(),
      }),
    onSuccess: (created) => {
      setFeedback({
        type: "success",
        text: `Awarded +${created.points_awarded} points to ${created.student_name || "student"}.`,
      });
      setShowManualModal(false);
      setSelectedStudent(null);
      setStudentQuery("");
      setAwardPoints("");
      setAwardSummary("");
      setAwardReason("");
      invalidateLedger();
    },
    onError: (err) =>
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to grant manual award."),
      }),
  });

  const statusActionMutation = useMutation({
    mutationFn: () =>
      actionTarget!.mode === "revoke"
        ? revokeContribution(actionTarget!.event.id, actionReason.trim())
        : reinstateContribution(actionTarget!.event.id, actionReason.trim()),
    onSuccess: (updated) => {
      setFeedback({
        type: "success",
        text: `Contribution #${updated.id} is now ${updated.status}. Badge eligibility was recalculated.`,
      });
      setActionTarget(null);
      setActionReason("");
      invalidateLedger();
    },
    onError: (err) =>
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to update contribution status."),
      }),
  });

  const resetFilters = () => {
    setSearchQ("");
    setFilterUserId("");
    setModuleFilter("");
    setStatusFilter("AWARDED");
    setRuleFilter("");
    setSourceFilter("");
    setDateFrom("");
    setDateTo("");
    setPage(1);
  };

  const handleManualSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!selectedStudent) {
      setFeedback({ type: "error", text: "Please select an active student recipient." });
      return;
    }
    const pts = Number(awardPoints);
    if (
      !Number.isInteger(pts) ||
      manualMin === null ||
      manualMax === null ||
      pts < manualMin ||
      pts > manualMax
    ) {
      setFeedback({
        type: "error",
        text:
          manualMin !== null && manualMax !== null
            ? `Points must be a whole number between ${manualMin} and ${manualMax}.`
            : "Manual award rule is currently unavailable.",
      });
      return;
    }
    if (!awardSummary.trim() || awardSummary.trim().length > 255) {
      setFeedback({ type: "error", text: "Summary is required (255 characters or fewer)." });
      return;
    }
    if (!awardReason.trim() || awardReason.trim().length > 500) {
      setFeedback({ type: "error", text: "Reason is required (500 characters or fewer)." });
      return;
    }
    awardMutation.mutate();
  };

  const handleActionSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!actionReason.trim() || actionReason.trim().length > 500) {
      setFeedback({
        type: "error",
        text: "A mandatory reason (500 characters or fewer) is required.",
      });
      return;
    }
    statusActionMutation.mutate();
  };

  return (
    <AppLayout title="Reputation Management">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <Award className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
              Reputation Management
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-0.5">
              Review student contribution events, grant manual positive awards, and revoke or
              reinstate awards with mandatory reasons.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setFeedback(null);
              setSelectedStudent(null);
              setStudentQuery("");
              setAwardPoints(manualMin !== null ? String(manualMin) : "");
              setAwardSummary("");
              setAwardReason("");
              setShowManualModal(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" />
            Grant Manual Award
          </button>
        </div>

        {/* Academic verification link card */}
        <div className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/50 dark:bg-indigo-950/30 p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <BookOpen className="w-5 h-5 text-indigo-600 dark:text-indigo-400 mt-0.5 shrink-0" />
            <div className="text-xs text-slate-700 dark:text-slate-300">
              <p className="font-semibold text-sm text-slate-900 dark:text-slate-100">
                Academic Resource Verification
              </p>
              <p className="mt-0.5">
                Verify active student uploads directly in the Academic Resources library to grant
                points once per resource.
              </p>
            </div>
          </div>
          <Link
            to="/academic-resources"
            className="rounded-lg border border-indigo-300 dark:border-indigo-800 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-medium text-indigo-700 dark:text-indigo-300 hover:bg-indigo-50 dark:hover:bg-indigo-950"
          >
            Open Academic Resources
          </Link>
        </div>

        {feedback && (
          <div
            role="status"
            className={`rounded-xl border px-4 py-3 text-sm flex items-center justify-between gap-3 ${
              feedback.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
            }`}
          >
            <span>{feedback.text}</span>
            <button type="button" onClick={() => setFeedback(null)} aria-label="Dismiss notice">
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Ledger Filters */}
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Search student or summary"
                value={searchQ}
                onChange={(e) => {
                  setSearchQ(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 pl-9 pr-3 py-2 text-sm"
              />
            </div>

            <select
              aria-label="Filter ledger by module"
              value={moduleFilter}
              onChange={(e) => {
                setModuleFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="">All Modules</option>
              {(Object.keys(MODULE_LABELS) as ContributionModule[]).map((mod) => (
                <option key={mod} value={mod}>
                  {MODULE_LABELS[mod]}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter ledger by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="AWARDED">Awarded</option>
              <option value="REVOKED">Revoked</option>
            </select>

            <select
              aria-label="Filter ledger by rule"
              value={ruleFilter}
              onChange={(e) => {
                setRuleFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="">All Rules</option>
              {(rulesQuery.data?.rules || []).map((r) => (
                <option key={r.code} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter ledger by source type"
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="">All Source Types</option>
              {(Object.keys(SOURCE_TYPE_LABELS) as SourceEntityType[]).map((s) => (
                <option key={s} value={s}>
                  {SOURCE_TYPE_LABELS[s]}
                </option>
              ))}
            </select>

            <input
              type="date"
              aria-label="Date from"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />

            <input
              type="date"
              aria-label="Date to"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />

            <button
              type="button"
              onClick={resetFilters}
              className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-2 text-sm font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              Reset Filters
            </button>
          </div>
        </section>

        {/* Ledger Table */}
        {ledgerQuery.isLoading ? (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            Loading contribution ledger...
          </div>
        ) : ledgerQuery.isError ? (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 p-4 flex flex-wrap items-center justify-between gap-3 text-sm text-rose-700 dark:text-rose-300"
          >
            <span>
              {extractApiErrorMessage(ledgerQuery.error, "Unable to load contribution ledger.")}
            </span>
            <button
              type="button"
              onClick={() => ledgerQuery.refetch()}
              className="rounded-lg border border-rose-300 dark:border-rose-800 px-3 py-1.5 text-xs font-medium"
            >
              Retry
            </button>
          </div>
        ) : (ledgerQuery.data?.contributions || []).length === 0 ? (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            No contribution events match your current filters.
          </div>
        ) : (
          <div className="space-y-3">
            <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">Student</th>
                    <th className="px-4 py-3 font-medium">Contribution</th>
                    <th className="px-4 py-3 font-medium">Source</th>
                    <th className="px-4 py-3 font-medium">Points</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">Created</th>
                    <th className="px-4 py-3 font-medium text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(ledgerQuery.data?.contributions || []).map((row) => (
                    <tr key={row.id} className="align-top">
                      <td className="px-4 py-3 whitespace-nowrap">
                        <p className="font-medium">{row.student_name || `User #${row.user_id}`}</p>
                        <p className="text-[11px] text-slate-500">ID: {row.user_id}</p>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-medium">{row.summary}</p>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {MODULE_LABELS[row.module] || row.module} • {row.rule_code}
                        </p>
                        {row.revocation_reason && (
                          <p className="text-[11px] text-rose-700 dark:text-rose-300 mt-1">
                            Revoked: {row.revocation_reason}
                            {row.revoked_by_name ? ` (${row.revoked_by_name})` : ""}
                          </p>
                        )}
                        {row.reinstatement_reason && (
                          <p className="text-[11px] text-indigo-700 dark:text-indigo-300 mt-1">
                            Reinstated: {row.reinstatement_reason}
                            {row.reinstated_by_name ? ` (${row.reinstated_by_name})` : ""}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300 whitespace-nowrap">
                        {SOURCE_TYPE_LABELS[row.source_entity_type] || row.source_entity_type}
                        {row.source_entity_id !== null ? ` #${row.source_entity_id}` : ""}
                      </td>
                      <td className="px-4 py-3 font-semibold whitespace-nowrap">
                        +{row.points_awarded}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            row.status === "AWARDED"
                              ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                              : "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                          }`}
                        >
                          {row.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                        {formatDateTime(row.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        {row.status === "AWARDED" ? (
                          <button
                            type="button"
                            onClick={() => {
                              setActionReason("");
                              setActionTarget({ event: row, mode: "revoke" });
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 dark:border-rose-900 px-2.5 py-1 text-xs font-medium text-rose-700 dark:text-rose-300 hover:bg-rose-50 dark:hover:bg-rose-950/50"
                          >
                            <Undo2 className="w-3.5 h-3.5" /> Revoke
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => {
                              setActionReason("");
                              setActionTarget({ event: row, mode: "reinstate" });
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 dark:border-indigo-900 px-2.5 py-1 text-xs font-medium text-indigo-700 dark:text-indigo-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/50"
                          >
                            <RotateCcw className="w-3.5 h-3.5" /> Reinstate
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {ledgerQuery.data && ledgerQuery.data.pagination.pages > 1 && (
              <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
                <span>
                  Page {ledgerQuery.data.pagination.page} of {ledgerQuery.data.pagination.pages} (
                  {ledgerQuery.data.pagination.total} total)
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 disabled:opacity-40"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" /> Previous
                  </button>
                  <button
                    type="button"
                    disabled={page >= ledgerQuery.data.pagination.pages}
                    onClick={() => setPage((p) => p + 1)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 disabled:opacity-40"
                  >
                    Next <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* MANUAL AWARD MODAL */}
      {showManualModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={handleManualSubmit}
            className="w-full max-w-lg rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Grant Manual Contribution Award</h3>
              <button
                type="button"
                onClick={() => setShowManualModal(false)}
                aria-label="Close manual award modal"
              >
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            {manualMin === null || manualMax === null ? (
              <div className="rounded-lg border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/40 p-3 text-xs text-amber-800 dark:text-amber-300">
                Manual award rule limits could not be loaded from the rules endpoint. Please ensure
                reputation rules are seeded before granting manual awards.
              </div>
            ) : (
              <p className="text-xs text-slate-600 dark:text-slate-400">
                Active students only. Allowed range: +{manualMin} to +{manualMax} points. Manual
                awards count toward milestone badges only (not All-Rounder).
              </p>
            )}

            {/* Student Picker */}
            <div className="space-y-2">
              <label className="text-xs font-medium text-slate-700 dark:text-slate-300 block">
                Search Active Student
              </label>
              <input
                type="text"
                placeholder="Type student name, email, or student ID"
                value={studentQuery}
                onChange={(e) => {
                  setStudentQuery(e.target.value);
                  setSelectedStudent(null);
                }}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              {selectedStudent && (
                <div className="rounded-lg border border-emerald-200 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/30 px-3 py-2 text-xs flex items-center justify-between">
                  <span>
                    Selected: <strong>{selectedStudent.full_name || selectedStudent.email}</strong>
                    {selectedStudent.department ? ` (${selectedStudent.department.code})` : ""}
                  </span>
                  <button
                    type="button"
                    onClick={() => setSelectedStudent(null)}
                    className="text-emerald-700 dark:text-emerald-300 underline"
                  >
                    Change
                  </button>
                </div>
              )}
              {!selectedStudent && studentQuery.trim().length > 0 && (
                <div className="max-h-40 overflow-y-auto rounded-lg border border-slate-200 dark:border-slate-700 divide-y divide-slate-100 dark:divide-slate-800">
                  {studentSearchQuery.isLoading ? (
                    <p className="p-2.5 text-xs text-slate-500">Searching students...</p>
                  ) : (studentSearchQuery.data?.users || []).length === 0 ? (
                    <p className="p-2.5 text-xs text-slate-500">No active students found.</p>
                  ) : (
                    (studentSearchQuery.data?.users || []).map((u) => (
                      <button
                        key={u.id}
                        type="button"
                        onClick={() => setSelectedStudent(u)}
                        className="w-full text-left px-3 py-2 text-xs hover:bg-slate-50 dark:hover:bg-slate-800"
                      >
                        <p className="font-medium">{u.full_name || u.email}</p>
                        <p className="text-slate-500">
                          {u.student_id || u.email}
                          {u.department ? ` • ${u.department.code}` : ""}
                        </p>
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>

            <div className="space-y-1">
              <label
                htmlFor="manual-award-points"
                className="text-xs font-medium text-slate-700 dark:text-slate-300 block"
              >
                Points {manualMin !== null && manualMax !== null ? `(${manualMin}–${manualMax})` : ""}
              </label>
              <input
                id="manual-award-points"
                type="number"
                required
                min={manualMin ?? undefined}
                max={manualMax ?? undefined}
                step={1}
                value={awardPoints}
                onChange={(e) => setAwardPoints(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="manual-award-summary"
                className="text-xs font-medium text-slate-700 dark:text-slate-300 block"
              >
                Summary ({awardSummary.length}/255)
              </label>
              <input
                id="manual-award-summary"
                type="text"
                required
                maxLength={255}
                value={awardSummary}
                onChange={(e) => setAwardSummary(e.target.value)}
                placeholder="Brief contribution title shown to the student"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="manual-award-reason"
                className="text-xs font-medium text-slate-700 dark:text-slate-300 block"
              >
                Mandatory Reason ({awardReason.length}/500)
              </label>
              <textarea
                id="manual-award-reason"
                required
                rows={3}
                maxLength={500}
                value={awardReason}
                onChange={(e) => setAwardReason(e.target.value)}
                placeholder="Explain why this manual award is being granted"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowManualModal(false)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={
                  awardMutation.isPending || manualMin === null || manualMax === null
                }
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {awardMutation.isPending ? "Granting..." : "Grant Award"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* REVOKE / REINSTATE MODAL */}
      {actionTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={handleActionSubmit}
            className="w-full max-w-md rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">
                {actionTarget.mode === "revoke"
                  ? "Revoke Contribution Award"
                  : "Reinstate Contribution Award"}
              </h3>
              <button
                type="button"
                onClick={() => setActionTarget(null)}
                aria-label="Close moderation modal"
              >
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <div className="rounded-lg bg-slate-50 dark:bg-slate-950 p-3 text-xs space-y-1">
              <p className="font-semibold">{actionTarget.event.summary}</p>
              <p className="text-slate-600 dark:text-slate-400">
                Student: {actionTarget.event.student_name || `User #${actionTarget.event.user_id}`}{" "}
                • +{actionTarget.event.points_awarded} pts
              </p>
              <p className="text-slate-500">
                Badge eligibility will be recalculated immediately and the student will be notified.
              </p>
            </div>

            <div className="space-y-1">
              <label
                htmlFor="moderation-reason"
                className="text-xs font-medium text-slate-700 dark:text-slate-300 block"
              >
                Mandatory Reason ({actionReason.length}/500)
              </label>
              <textarea
                id="moderation-reason"
                required
                rows={3}
                maxLength={500}
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
                placeholder={
                  actionTarget.mode === "revoke"
                    ? "Explain why this award is being revoked"
                    : "Explain why this award is being reinstated"
                }
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setActionTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={statusActionMutation.isPending}
                className={`rounded-lg px-4 py-2 text-sm font-medium text-white disabled:opacity-50 ${
                  actionTarget.mode === "revoke"
                    ? "bg-rose-600 hover:bg-rose-700"
                    : "bg-indigo-600 hover:bg-indigo-700"
                }`}
              >
                {statusActionMutation.isPending
                  ? "Saving..."
                  : actionTarget.mode === "revoke"
                    ? "Confirm Revoke"
                    : "Confirm Reinstate"}
              </button>
            </div>
          </form>
        </div>
      )}
    </AppLayout>
  );
}
