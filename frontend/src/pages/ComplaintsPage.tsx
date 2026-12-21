import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Clock,
  FileDown,
  Plus,
  RotateCcw,
  Search,
  UserCheck,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { listDepartments } from "../services/adminService";
import { extractApiErrorMessage } from "../services/apiClient";
import { openAuthenticatedAttachment } from "../services/bulletinService";
import {
  assignComplaint,
  listComplaints,
  listComplaintStaffOptions,
  reopenComplaint,
  submitComplaint,
  updateComplaintStatus,
} from "../services/complaintService";
import {
  COMPLAINT_CATEGORY_LABELS,
  type Complaint,
  type ComplaintCategory,
} from "../types/complaint";

type ScopeTab = "mine" | "assigned" | "all";

const STATUS_STYLE: Record<string, string> = {
  SUBMITTED: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  UNDER_REVIEW: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300",
  ASSIGNED: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  IN_PROGRESS: "bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300",
  RESOLVED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  REJECTED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  REOPENED: "bg-orange-50 text-orange-700 dark:bg-orange-950 dark:text-orange-300",
};

export function ComplaintsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMINISTRATOR";
  const isStaff = user?.role === "FACULTY" || isAdmin;

  const [scope, setScope] = useState<ScopeTab>(isAdmin ? "all" : "mine");
  const [searchQ, setSearchQ] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Submit modal
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<ComplaintCategory>("INFRASTRUCTURE");
  const [locationHint, setLocationHint] = useState("");
  const [attachment, setAttachment] = useState<File | null>(null);

  // Assign modal (Admin)
  const [assignTarget, setAssignTarget] = useState<Complaint | null>(null);
  const [assignDeptId, setAssignDeptId] = useState("");
  const [assignUserId, setAssignUserId] = useState("");
  const [assignNote, setAssignNote] = useState("");

  // Update status modal (Admin or Assigned staff)
  const [updateTarget, setUpdateTarget] = useState<Complaint | null>(null);
  const [nextStatus, setNextStatus] = useState("IN_PROGRESS");
  const [staffResp, setStaffResp] = useState("");
  const [resolutionRemarks, setResolutionRemarks] = useState("");

  // Reopen modal
  const [reopenTarget, setReopenTarget] = useState<Complaint | null>(null);
  const [reopenReason, setReopenReason] = useState("");

  const { data: complaints = [], isLoading } = useQuery({
    queryKey: ["complaints", scope, searchQ, catFilter, statusFilter],
    queryFn: () =>
      listComplaints({
        scope,
        q: searchQ,
        category: catFilter,
        status: statusFilter,
      }),
  });

  const { data: departments = [] } = useQuery({
    queryKey: ["departments-active"],
    queryFn: () => listDepartments(false),
    enabled: isAdmin,
  });

  const { data: staffOptions = [] } = useQuery({
    queryKey: ["complaints-staff"],
    queryFn: listComplaintStaffOptions,
    enabled: isAdmin,
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["complaints"] });
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const createMutation = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("title", title);
      form.append("description", description);
      form.append("category", category);
      if (locationHint) form.append("location_hint", locationHint);
      if (attachment) form.append("attachment", attachment);
      return submitComplaint(form);
    },
    onSuccess: () => {
      setShowCreate(false);
      setTitle("");
      setDescription("");
      setLocationHint("");
      setAttachment(null);
      setFeedback({ type: "success", text: "Complaint submitted." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Submission failed.") }),
  });

  const assignMutation = useMutation({
    mutationFn: () =>
      assignComplaint(assignTarget!.id, {
        assigned_department_id: assignDeptId ? Number(assignDeptId) : undefined,
        assigned_to_user_id: assignUserId ? Number(assignUserId) : undefined,
        note: assignNote,
      }),
    onSuccess: () => {
      setAssignTarget(null);
      setAssignDeptId("");
      setAssignUserId("");
      setAssignNote("");
      setFeedback({ type: "success", text: "Complaint assigned." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Assignment failed.") }),
  });

  const statusMutation = useMutation({
    mutationFn: () =>
      updateComplaintStatus(updateTarget!.id, {
        status: nextStatus,
        staff_response: staffResp,
        resolution_remarks: resolutionRemarks,
      }),
    onSuccess: () => {
      setUpdateTarget(null);
      setStaffResp("");
      setResolutionRemarks("");
      setFeedback({ type: "success", text: "Complaint updated." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Update failed.") }),
  });

  const reopenMutation = useMutation({
    mutationFn: () => reopenComplaint(reopenTarget!.id, reopenReason),
    onSuccess: () => {
      setReopenTarget(null);
      setReopenReason("");
      setFeedback({ type: "success", text: "Complaint reopened." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Reopen failed.") }),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    createMutation.mutate();
  };

  return (
    <AppLayout title="Complaint Management">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Submit campus issues, track assignment, and view resolution history.
          </p>
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" />
            Submit Complaint
          </button>
        </div>

        {feedback && (
          <div
            className={`rounded-lg border px-4 py-2.5 text-sm ${
              feedback.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
            }`}
          >
            {feedback.text}
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          {(
            [
              ["mine", "My Complaints"],
              ...(isStaff ? [["assigned", "Assigned to Me"]] : []),
              ...(isAdmin ? [["all", "All Campus Complaints"]] : []),
            ] as [ScopeTab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setScope(key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                scope === key
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search complaints..."
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <select
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">All Categories</option>
            {Object.entries(COMPLAINT_CATEGORY_LABELS).map(([val, label]) => (
              <option key={val} value={val}>
                {label}
              </option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            {Object.keys(STATUS_STYLE).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        {isLoading ? (
          <p className="text-sm text-slate-500 py-8 text-center">Loading complaints...</p>
        ) : complaints.length === 0 ? (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            No complaints in this view.
          </div>
        ) : (
          <div className="space-y-4">
            {complaints.map((c) => {
              const canManage = isAdmin || c.assigned_to_user_id === user?.id;
              return (
                <article
                  key={c.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2">
                      <AlertCircle className="w-4 h-4 text-indigo-500" />
                      <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                        {COMPLAINT_CATEGORY_LABELS[c.category]}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 font-semibold ${
                          STATUS_STYLE[c.status] || ""
                        }`}
                      >
                        {c.status}
                      </span>
                    </div>
                    <span className="text-slate-500">
                      Submitted:{" "}
                      {c.created_at ? new Date(c.created_at).toLocaleString() : "—"}
                    </span>
                  </div>

                  <div>
                    <h2 className="text-base font-bold">{c.title}</h2>
                    <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
                      {c.description}
                    </p>
                    {c.location_hint && (
                      <p className="mt-1 text-xs text-slate-500">Location: {c.location_hint}</p>
                    )}
                  </div>

                  {(c.assigned_department || c.assigned_to_name || c.staff_response || c.resolution_remarks) && (
                    <div className="rounded-lg bg-slate-50 dark:bg-slate-950 p-3 text-xs space-y-1">
                      {(c.assigned_department || c.assigned_to_name) && (
                        <p>
                          <strong>Assigned:</strong>{" "}
                          {c.assigned_department ? c.assigned_department.code : ""}{" "}
                          {c.assigned_to_name ? `• ${c.assigned_to_name}` : ""}
                        </p>
                      )}
                      {c.staff_response && (
                        <p>
                          <strong>Staff Response:</strong> {c.staff_response}
                        </p>
                      )}
                      {c.resolution_remarks && (
                        <p className="text-emerald-700 dark:text-emerald-400">
                          <strong>Resolution Remarks:</strong> {c.resolution_remarks}
                        </p>
                      )}
                    </div>
                  )}

                  {c.history && c.history.length > 0 && (
                    <details className="text-xs text-slate-500">
                      <summary className="cursor-pointer font-medium hover:text-slate-800 dark:hover:text-slate-200 inline-flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5" /> Status History ({c.history.length})
                      </summary>
                      <ul className="mt-2 space-y-1 pl-4 border-l border-slate-200 dark:border-slate-700">
                        {c.history.map((h) => (
                          <li key={h.id}>
                            <strong>{h.to_status}</strong> by {h.actor_name} — {h.note}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
                    <span className="text-slate-500">
                      Reported by {c.reporter_name || "User"} ({c.reporter_role})
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {c.attachment_url && (
                        <button
                          type="button"
                          onClick={() =>
                            openAuthenticatedAttachment(c.attachment_url!, `complaint_${c.id}`)
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-2.5 py-1.5"
                        >
                          <FileDown className="w-3.5 h-3.5" /> Attachment
                        </button>
                      )}
                      {isAdmin && (
                        <button
                          type="button"
                          onClick={() => setAssignTarget(c)}
                          className="inline-flex items-center gap-1 rounded-lg border border-amber-300 px-2.5 py-1.5 font-medium text-amber-700 dark:text-amber-300"
                        >
                          <UserCheck className="w-3.5 h-3.5" /> Assign
                        </button>
                      )}
                      {canManage && (
                        <button
                          type="button"
                          onClick={() => {
                            setUpdateTarget(c);
                            setNextStatus("IN_PROGRESS");
                          }}
                          className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white"
                        >
                          Update Status
                        </button>
                      )}
                      {c.reporter_id === user?.id &&
                        (c.status === "RESOLVED" || c.status === "REJECTED") && (
                          <button
                            type="button"
                            onClick={() => setReopenTarget(c)}
                            className="inline-flex items-center gap-1 rounded-lg border border-orange-300 px-2.5 py-1.5 font-medium text-orange-700 dark:text-orange-300"
                          >
                            <RotateCcw className="w-3.5 h-3.5" /> Reopen
                          </button>
                        )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* SUBMIT COMPLAINT MODAL */}
        {showCreate && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={handleSubmit}
              className="w-full max-w-lg rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Submit Campus Complaint</h2>
                <button type="button" onClick={() => setShowCreate(false)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <input
                type="text"
                required
                placeholder="Complaint Title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as ComplaintCategory)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                {Object.entries(COMPLAINT_CATEGORY_LABELS).map(([val, label]) => (
                  <option key={val} value={val}>
                    {label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Building / Room / Location (optional)"
                value={locationHint}
                onChange={(e) => setLocationHint(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <textarea
                required
                rows={4}
                placeholder="Describe the issue clearly..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div>
                <label className="block text-xs text-slate-500 mb-1">
                  Evidence Attachment (PDF/Image, max 5 MB, optional)
                </label>
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp"
                  onChange={(e) => setAttachment(e.target.files?.[0] || null)}
                  className="text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white"
              >
                {createMutation.isPending ? "Submitting..." : "Submit Complaint"}
              </button>
            </form>
          </div>
        )}

        {/* ASSIGN MODAL (ADMIN) */}
        {assignTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                assignMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Assign Complaint</h2>
                <button type="button" onClick={() => setAssignTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <select
                value={assignDeptId}
                onChange={(e) => setAssignDeptId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                <option value="">-- Optional Department --</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
              <select
                value={assignUserId}
                onChange={(e) => setAssignUserId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                <option value="">-- Optional Responsible Staff/Admin --</option>
                {staffOptions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.full_name} ({s.role}
                    {s.designation ? ` • ${s.designation}` : ""})
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Assignment note (optional)"
                value={assignNote}
                onChange={(e) => setAssignNote(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white"
              >
                Confirm Assignment
              </button>
            </form>
          </div>
        )}

        {/* UPDATE STATUS MODAL */}
        {updateTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                statusMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Update Complaint Status</h2>
                <button type="button" onClick={() => setUpdateTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <select
                value={nextStatus}
                onChange={(e) => setNextStatus(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                <option value="UNDER_REVIEW">UNDER_REVIEW</option>
                <option value="IN_PROGRESS">IN_PROGRESS</option>
                <option value="RESOLVED">RESOLVED</option>
                <option value="REJECTED">REJECTED</option>
              </select>
              <textarea
                rows={2}
                placeholder="Staff response (visible to reporter)"
                value={staffResp}
                onChange={(e) => setStaffResp(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <textarea
                rows={2}
                placeholder="Resolution / rejection remarks"
                value={resolutionRemarks}
                onChange={(e) => setResolutionRemarks(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white"
              >
                Save Update
              </button>
            </form>
          </div>
        )}

        {/* REOPEN MODAL */}
        {reopenTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                reopenMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Reopen Complaint</h2>
                <button type="button" onClick={() => setReopenTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <textarea
                required
                rows={3}
                placeholder="Explain why the issue needs further attention..."
                value={reopenReason}
                onChange={(e) => setReopenReason(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded-lg bg-orange-600 px-4 py-2 text-sm font-medium text-white"
              >
                Reopen Complaint
              </button>
            </form>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
