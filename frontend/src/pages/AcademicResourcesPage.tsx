import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  Edit3,
  Eye,
  FileWarning,
  Flag,
  FolderTree,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { listDepartments } from "../services/adminService";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  downloadAcademicResource,
  fetchAcademicPdfPreviewUrl,
  listAcademicResourceReports,
  listAcademicResources,
  listAcademicSubjects,
  removeAcademicResource,
  reportAcademicResource,
  resolveAcademicResourceReport,
  restoreAcademicResource,
  updateAcademicResource,
  uploadAcademicResource,
  verifyAcademicResource,
} from "../services/academicResourceService";
import {
  ACADEMIC_RESOURCE_TYPE_LABELS,
  type AcademicResource,
  type AcademicResourceReport,
  type AcademicResourceType,
} from "../types/academicResource";

type ActiveTab = "library" | "mine" | "reports";

const SEMESTERS = Array.from({ length: 12 }, (_, idx) => idx + 1);

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function AcademicResourcesPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMINISTRATOR";

  const [activeTab, setActiveTab] = useState<ActiveTab>("library");
  const [searchQ, setSearchQ] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [semFilter, setSemFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [includeRemoved, setIncludeRemoved] = useState(false);
  const [groupBySubject, setGroupBySubject] = useState(false);
  const [reportStatusFilter, setReportStatusFilter] = useState("OPEN");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Upload modal
  const [showUpload, setShowUpload] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [departmentId, setDepartmentId] = useState(
    user?.department?.id ? String(user.department.id) : ""
  );
  const [semester, setSemester] = useState(
    user?.semester ? String(user.semester) : "1"
  );
  const [subjectCode, setSubjectCode] = useState("");
  const [subjectName, setSubjectName] = useState("");
  const [resourceType, setResourceType] = useState<AcademicResourceType>("NOTES");
  const [file, setFile] = useState<File | null>(null);

  // Edit modal
  const [editTarget, setEditTarget] = useState<AcademicResource | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editDeptId, setEditDeptId] = useState("");
  const [editSemester, setEditSemester] = useState("1");
  const [editSubjectCode, setEditSubjectCode] = useState("");
  const [editSubjectName, setEditSubjectName] = useState("");
  const [editType, setEditType] = useState<AcademicResourceType>("NOTES");

  // Report modal
  const [reportTarget, setReportTarget] = useState<AcademicResource | null>(null);
  const [reportReason, setReportReason] = useState("");

  // Moderation resolve modal
  const [resolveTarget, setResolveTarget] = useState<AcademicResourceReport | null>(null);
  const [resolveAction, setResolveAction] = useState<"DISMISS" | "REMOVE_RESOURCE">(
    "REMOVE_RESOURCE"
  );
  const [resolveNote, setResolveNote] = useState("");

  // Authenticated PDF preview modal
  const [previewTitle, setPreviewTitle] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  // Admin verification modal (Phase 14)
  const [verifyTarget, setVerifyTarget] = useState<AcademicResource | null>(null);
  const [verifyNote, setVerifyNote] = useState("");

  useEffect(() => {
    return () => {
      if (previewUrl) window.URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const { data: departments = [] } = useQuery({
    queryKey: ["departments-active"],
    queryFn: () => listDepartments(false),
  });

  const { data: subjects = [] } = useQuery({
    queryKey: ["academic-subjects", deptFilter, semFilter],
    queryFn: () =>
      listAcademicSubjects({
        department_id: deptFilter || undefined,
        semester: semFilter || undefined,
      }),
    enabled: activeTab !== "reports",
  });

  const { data: resources = [], isLoading: resourcesLoading } = useQuery({
    queryKey: [
      "academic-resources",
      activeTab,
      deptFilter,
      semFilter,
      typeFilter,
      subjectFilter,
      searchQ,
      includeRemoved,
    ],
    queryFn: () =>
      listAcademicResources({
        scope: activeTab === "mine" ? "mine" : "all",
        department_id: deptFilter || undefined,
        semester: semFilter || undefined,
        resource_type: typeFilter || undefined,
        subject: subjectFilter || undefined,
        q: searchQ || undefined,
        include_removed: isAdmin && activeTab === "library" && includeRemoved,
      }),
    enabled: activeTab !== "reports",
  });

  const { data: reports = [], isLoading: reportsLoading } = useQuery({
    queryKey: ["academic-reports", reportStatusFilter],
    queryFn: () => listAcademicResourceReports(reportStatusFilter || undefined),
    enabled: isAdmin && activeTab === "reports",
  });

  const groupedResources = useMemo(() => {
    const groups = new Map<string, AcademicResource[]>();
    for (const item of resources) {
      const key = item.subject_code
        ? `${item.subject_code} — ${item.subject_name}`
        : item.subject_name;
      const list = groups.get(key) || [];
      list.push(item);
      groups.set(key, list);
    }
    return Array.from(groups.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [resources]);

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["academic-resources"] });
    queryClient.invalidateQueries({ queryKey: ["academic-subjects"] });
    queryClient.invalidateQueries({ queryKey: ["academic-reports"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  const resetUploadForm = () => {
    setTitle("");
    setDescription("");
    setDepartmentId(user?.department?.id ? String(user.department.id) : "");
    setSemester(user?.semester ? String(user.semester) : "1");
    setSubjectCode("");
    setSubjectName("");
    setResourceType("NOTES");
    setFile(null);
  };

  const uploadMutation = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("title", title.trim());
      form.append("description", description.trim());
      form.append("department_id", departmentId);
      form.append("semester", semester);
      if (subjectCode.trim()) form.append("subject_code", subjectCode.trim());
      form.append("subject_name", subjectName.trim());
      form.append("resource_type", resourceType);
      if (file) form.append("file", file);
      return uploadAcademicResource(form);
    },
    onSuccess: () => {
      setFeedback({ type: "success", text: "Academic resource uploaded successfully." });
      setShowUpload(false);
      resetUploadForm();
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Upload failed.") }),
  });

  const editMutation = useMutation({
    mutationFn: () =>
      updateAcademicResource(editTarget!.id, {
        title: editTitle.trim(),
        description: editDescription.trim(),
        department_id: Number(editDeptId),
        semester: Number(editSemester),
        subject_code: editSubjectCode.trim(),
        subject_name: editSubjectName.trim(),
        resource_type: editType,
      }),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Resource metadata updated." });
      setEditTarget(null);
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Update failed.") }),
  });

  const removeMutation = useMutation({
    mutationFn: (id: number) => removeAcademicResource(id),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Resource removed from library." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Remove failed.") }),
  });

  const restoreMutation = useMutation({
    mutationFn: (id: number) => restoreAcademicResource(id),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Resource restored to active library." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Restore failed.") }),
  });

  const verifyMutation = useMutation({
    mutationFn: () => verifyAcademicResource(verifyTarget!.id, verifyNote.trim()),
    onSuccess: (res) => {
      setFeedback({
        type: "success",
        text: res.reputation_awarded
          ? "Resource verified and reputation points awarded to the student uploader."
          : "Resource verified (no additional reputation points were awarded).",
      });
      setVerifyTarget(null);
      setVerifyNote("");
      invalidateAll();
      queryClient.invalidateQueries({ queryKey: ["reputation"] });
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Verification failed.") }),
  });

  const reportMutation = useMutation({
    mutationFn: () => reportAcademicResource(reportTarget!.id, reportReason.trim()),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Report submitted for administrator review." });
      setReportTarget(null);
      setReportReason("");
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Report failed.") }),
  });

  const resolveMutation = useMutation({
    mutationFn: () =>
      resolveAcademicResourceReport(resolveTarget!.id, {
        action: resolveAction,
        resolution_note: resolveNote.trim(),
      }),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Moderation decision recorded." });
      setResolveTarget(null);
      setResolveNote("");
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Moderation failed.") }),
  });

  const openEditModal = (item: AcademicResource) => {
    setEditTarget(item);
    setEditTitle(item.title);
    setEditDescription(item.description);
    setEditDeptId(item.department ? String(item.department.id) : "");
    setEditSemester(String(item.semester));
    setEditSubjectCode(item.subject_code || "");
    setEditSubjectName(item.subject_name);
    setEditType(item.resource_type);
  };

  const handlePreviewPdf = async (item: AcademicResource) => {
    setPreviewLoading(true);
    setPreviewTitle(`${item.title} — ${item.original_filename}`);
    try {
      if (previewUrl) window.URL.revokeObjectURL(previewUrl);
      const url = await fetchAcademicPdfPreviewUrl(item.download_url);
      setPreviewUrl(url);
    } catch (err) {
      setPreviewTitle(null);
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to load PDF preview."),
      });
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleDownload = async (item: AcademicResource) => {
    try {
      await downloadAcademicResource(item.download_url, item.original_filename);
      invalidateAll();
    } catch (err) {
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to download file."),
      });
    }
  };

  const closePreview = () => {
    if (previewUrl) window.URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setPreviewTitle(null);
  };

  const handleUploadSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!departmentId) {
      setFeedback({ type: "error", text: "Please select a department." });
      return;
    }
    if (!file) {
      setFeedback({ type: "error", text: "Please choose a file to upload." });
      return;
    }
    uploadMutation.mutate();
  };

  const renderCard = (item: AcademicResource) => {
    const canManage = isAdmin || item.uploader_id === user?.id;
    const canReport = item.status === "ACTIVE" && item.uploader_id !== user?.id;

    return (
      <article
        key={item.id}
        className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-col justify-between gap-3"
      >
        <div className="space-y-2">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="font-semibold text-sm">{item.title}</h3>
              <p className="text-xs text-indigo-600 dark:text-indigo-400 mt-0.5">
                {item.subject_code ? `${item.subject_code} • ` : ""}
                {item.subject_name} • Sem {item.semester}
                {item.department ? ` • ${item.department.code}` : ""}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] font-medium">
                {ACADEMIC_RESOURCE_TYPE_LABELS[item.resource_type]}
              </span>
              {item.status === "ACTIVE" &&
                (item.is_verified ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 px-2 py-0.5 text-[11px] font-semibold">
                    <CheckCircle2 className="w-3 h-3" /> Verified
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 px-2 py-0.5 text-[11px] font-medium">
                    <Clock className="w-3 h-3" /> Pending Verification
                  </span>
                ))}
              {item.status === "REMOVED" && (
                <span className="rounded-full bg-rose-50 dark:bg-rose-950 text-rose-700 dark:text-rose-300 px-2 py-0.5 text-[11px] font-semibold">
                  REMOVED
                </span>
              )}
            </div>
          </div>

          <p className="text-xs text-slate-600 dark:text-slate-300">{item.description}</p>

          <div className="text-[11px] text-slate-500 dark:text-slate-400 flex flex-wrap gap-x-3 gap-y-1">
            <span>
              File: {item.original_filename} ({formatBytes(item.file_size_bytes)})
            </span>
            <span>Downloads: {item.download_count}</span>
            <span>
              Uploaded by: {item.uploader_name}
              {item.uploader_role ? ` (${item.uploader_role}` : ""}
              {item.uploader_designation ? ` • ${item.uploader_designation}` : ""}
              {item.uploader_role ? ")" : ""}
            </span>
          </div>

          {item.is_verified && item.verification_note && (
            <p className="text-[11px] rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 px-2.5 py-1.5">
              Verification note: {item.verification_note}
            </p>
          )}

          {item.moderation_note && item.status === "REMOVED" && (
            <p className="text-[11px] rounded-lg bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 px-2.5 py-1.5">
              Moderation note: {item.moderation_note}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
          <div className="flex flex-wrap items-center gap-1.5">
            {item.can_preview_pdf && (
              <button
                type="button"
                onClick={() => handlePreviewPdf(item)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                <Eye className="w-3.5 h-3.5" />
                Preview PDF
              </button>
            )}
            <button
              type="button"
              onClick={() => handleDownload(item)}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-indigo-700"
            >
              <Download className="w-3.5 h-3.5" />
              Download
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {isAdmin &&
              item.status === "ACTIVE" &&
              !item.is_verified &&
              item.uploader_id !== user?.id && (
                <button
                  type="button"
                  onClick={() => {
                    setVerifyNote("");
                    setVerifyTarget(item);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 dark:border-emerald-900 bg-emerald-50/70 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 px-2 py-1 text-xs font-medium hover:bg-emerald-100 dark:hover:bg-emerald-900/50"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Verify
                </button>
              )}
            {canManage && (
              <>
                <button
                  type="button"
                  onClick={() => openEditModal(item)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-2 py-1 text-xs hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  Edit
                </button>
                {item.status === "ACTIVE" ? (
                  <button
                    type="button"
                    onClick={() => removeMutation.mutate(item.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 dark:border-rose-900 text-rose-700 dark:text-rose-300 px-2 py-1 text-xs hover:bg-rose-50 dark:hover:bg-rose-950/50"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Remove
                  </button>
                ) : (
                  isAdmin && (
                    <button
                      type="button"
                      onClick={() => restoreMutation.mutate(item.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 dark:border-emerald-900 text-emerald-700 dark:text-emerald-300 px-2 py-1 text-xs hover:bg-emerald-50 dark:hover:bg-emerald-950/50"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      Restore
                    </button>
                  )
                )}
              </>
            )}
            {canReport && (
              <button
                type="button"
                onClick={() => {
                  setReportReason("");
                  setReportTarget(item);
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-amber-200 dark:border-amber-900 text-amber-700 dark:text-amber-300 px-2 py-1 text-xs hover:bg-amber-50 dark:hover:bg-amber-950/40"
              >
                <Flag className="w-3.5 h-3.5" />
                Report
              </button>
            )}
          </div>
        </div>
      </article>
    );
  };

  return (
    <AppLayout title="Academic Resources">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
              Academic Resources
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-0.5">
              Share and download subject-wise notes, question papers, lab manuals, presentations,
              and assignments.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setFeedback(null);
              resetUploadForm();
              setShowUpload(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" />
            Upload Resource
          </button>
        </div>

        {feedback && (
          <div
            role="alert"
            className={`rounded-lg border px-4 py-3 text-sm flex items-center justify-between gap-2 ${
              feedback.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
                : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300"
            }`}
          >
            <span>{feedback.text}</span>
            <button type="button" onClick={() => setFeedback(null)} aria-label="Dismiss message">
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          <button
            type="button"
            onClick={() => setActiveTab("library")}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
              activeTab === "library"
                ? "bg-indigo-600 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            Resource Library
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("mine")}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
              activeTab === "mine"
                ? "bg-indigo-600 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            My Uploads
          </button>
          {isAdmin && (
            <button
              type="button"
              onClick={() => setActiveTab("reports")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
                activeTab === "reports"
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              <FileWarning className="w-3.5 h-3.5" />
              Moderation Queue
            </button>
          )}
        </div>

        {activeTab === "reports" && isAdmin ? (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <select
                value={reportStatusFilter}
                onChange={(e) => setReportStatusFilter(e.target.value)}
                aria-label="Filter reports by status"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="OPEN">Open Reports</option>
                <option value="RESOLVED">Resolved (Removed)</option>
                <option value="DISMISSED">Dismissed</option>
                <option value="">All Reports</option>
              </select>
            </div>
            {reportsLoading ? (
              <p className="text-sm text-slate-500">Loading moderation reports...</p>
            ) : reports.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-8 text-center text-sm text-slate-500">
                No moderation reports in this filter.
              </div>
            ) : (
              <div className="space-y-3">
                {reports.map((rep) => (
                  <div
                    key={rep.id}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-start justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <h3 className="font-semibold text-sm">
                          {rep.resource_title || `Resource #${rep.academic_resource_id}`}
                        </h3>
                        <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] font-semibold">
                          {rep.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 dark:text-slate-300">
                        Reason: {rep.reason}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        Reported by {rep.reporter_name}
                        {rep.resource_subject ? ` • Subject: ${rep.resource_subject}` : ""}
                        {rep.resolution_note ? ` • Resolution: ${rep.resolution_note}` : ""}
                      </p>
                    </div>
                    {rep.status === "OPEN" && (
                      <button
                        type="button"
                        onClick={() => {
                          setResolveTarget(rep);
                          setResolveAction("REMOVE_RESOURCE");
                          setResolveNote("");
                        }}
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                      >
                        Review Report
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <>
            {/* Search & filters */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              <div className="relative lg:col-span-2">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Search title, subject, description, filename..."
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
                />
              </div>
              <select
                value={deptFilter}
                onChange={(e) => setDeptFilter(e.target.value)}
                aria-label="Filter by department"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
              <select
                value={semFilter}
                onChange={(e) => setSemFilter(e.target.value)}
                aria-label="Filter by semester"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Semesters</option>
                {SEMESTERS.map((s) => (
                  <option key={s} value={s}>
                    Semester {s}
                  </option>
                ))}
              </select>
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                aria-label="Filter by resource type"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Types</option>
                {Object.entries(ACADEMIC_RESOURCE_TYPE_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={subjectFilter}
                  onChange={(e) => setSubjectFilter(e.target.value)}
                  aria-label="Filter by subject"
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs"
                >
                  <option value="">All Subjects</option>
                  {subjects.map((sub) => (
                    <option
                      key={`${sub.subject_code || ""}-${sub.subject_name}`}
                      value={sub.subject_name}
                    >
                      {sub.subject_code ? `${sub.subject_code} — ` : ""}
                      {sub.subject_name} ({sub.resource_count})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setGroupBySubject((prev) => !prev)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                    groupBySubject
                      ? "border-indigo-300 bg-indigo-50 text-indigo-700 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300"
                      : "border-slate-300 dark:border-slate-700"
                  }`}
                >
                  <FolderTree className="w-3.5 h-3.5" />
                  Group by Subject
                </button>
              </div>
              {isAdmin && activeTab === "library" && (
                <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400">
                  <input
                    type="checkbox"
                    checked={includeRemoved}
                    onChange={(e) => setIncludeRemoved(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  Show removed items
                </label>
              )}
            </div>

            {resourcesLoading ? (
              <p className="text-sm text-slate-500">Loading academic resources...</p>
            ) : resources.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-8 text-center text-sm text-slate-500">
                No academic resources match your current filters.
              </div>
            ) : groupBySubject ? (
              <div className="space-y-6">
                {groupedResources.map(([subjectLabel, items]) => (
                  <section key={subjectLabel} className="space-y-3">
                    <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 border-b border-slate-200 dark:border-slate-800 pb-1">
                      {subjectLabel} ({items.length})
                    </h3>
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                      {items.map(renderCard)}
                    </div>
                  </section>
                ))}
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {resources.map(renderCard)}
              </div>
            )}
          </>
        )}
      </div>

      {/* Upload Modal */}
      {showUpload && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Upload Academic Resource</h3>
              <button
                type="button"
                onClick={() => setShowUpload(false)}
                aria-label="Close modal"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleUploadSubmit} className="space-y-3">
              <div>
                <label className="block text-xs font-medium mb-1">Title *</label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Unit 3 Normalization Lecture Notes"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Department *</label>
                  <select
                    required
                    value={departmentId}
                    onChange={(e) => setDepartmentId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    <option value="">Select Department</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.code} — {d.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Semester *</label>
                  <select
                    required
                    value={semester}
                    onChange={(e) => setSemester(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    {SEMESTERS.map((s) => (
                      <option key={s} value={s}>
                        Semester {s}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Subject Name *</label>
                  <input
                    required
                    value={subjectName}
                    onChange={(e) => setSubjectName(e.target.value)}
                    placeholder="e.g. Operating Systems"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Subject Code (optional)</label>
                  <input
                    value={subjectCode}
                    onChange={(e) => setSubjectCode(e.target.value)}
                    placeholder="e.g. CS401"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Resource Type *</label>
                <select
                  value={resourceType}
                  onChange={(e) => setResourceType(e.target.value as AcademicResourceType)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                >
                  {Object.entries(ACADEMIC_RESOURCE_TYPE_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Description *</label>
                <textarea
                  required
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe what topics this file covers."
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  File (PDF, JPG, JPEG, PNG, DOCX, PPTX, TXT — max 10 MB) *
                </label>
                <input
                  type="file"
                  required
                  accept=".pdf,.jpg,.jpeg,.png,.docx,.pptx,.txt"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="w-full text-xs file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-indigo-700"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowUpload(false)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploadMutation.isPending}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {uploadMutation.isPending ? "Uploading..." : "Upload"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Metadata Modal */}
      {editTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              editMutation.mutate();
            }}
            className="w-full max-w-lg rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl space-y-3"
          >
            <h3 className="text-lg font-semibold">Edit Resource Details</h3>
            <input
              required
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <select
                required
                value={editDeptId}
                onChange={(e) => setEditDeptId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code}
                  </option>
                ))}
              </select>
              <select
                value={editSemester}
                onChange={(e) => setEditSemester(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                {SEMESTERS.map((s) => (
                  <option key={s} value={s}>
                    Semester {s}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                value={editSubjectName}
                onChange={(e) => setEditSubjectName(e.target.value)}
                placeholder="Subject Name"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <input
                value={editSubjectCode}
                onChange={(e) => setEditSubjectCode(e.target.value)}
                placeholder="Subject Code"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>
            <select
              value={editType}
              onChange={(e) => setEditType(e.target.value as AcademicResourceType)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              {Object.entries(ACADEMIC_RESOURCE_TYPE_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
            <textarea
              required
              rows={3}
              value={editDescription}
              onChange={(e) => setEditDescription(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={editMutation.isPending}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                Save Changes
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Report Modal */}
      {reportTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              reportMutation.mutate();
            }}
            className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl space-y-3"
          >
            <h3 className="text-lg font-semibold">Report Resource</h3>
            <p className="text-xs text-slate-500">{reportTarget.title}</p>
            <textarea
              required
              rows={3}
              value={reportReason}
              onChange={(e) => setReportReason(e.target.value)}
              placeholder="Explain why this file is inappropriate, corrupted, or outdated."
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setReportTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={reportMutation.isPending}
                className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                Submit Report
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Admin Resolve Report Modal */}
      {resolveTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              resolveMutation.mutate();
            }}
            className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl space-y-3"
          >
            <h3 className="text-lg font-semibold">Moderate Reported Resource</h3>
            <p className="text-xs text-slate-500">{resolveTarget.resource_title}</p>
            <select
              value={resolveAction}
              onChange={(e) =>
                setResolveAction(e.target.value as "DISMISS" | "REMOVE_RESOURCE")
              }
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="REMOVE_RESOURCE">Remove Resource</option>
              <option value="DISMISS">Dismiss Report</option>
            </select>
            <textarea
              required
              rows={3}
              value={resolveNote}
              onChange={(e) => setResolveNote(e.target.value)}
              placeholder="Required moderation decision note"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setResolveTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={resolveMutation.isPending}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                Confirm Decision
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Admin Verification Modal (Phase 14) */}
      {verifyTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (verifyNote.trim().length > 500) {
                setFeedback({
                  type: "error",
                  text: "Verification note must be 500 characters or fewer.",
                });
                return;
              }
              verifyMutation.mutate();
            }}
            className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Verify Academic Resource</h3>
              <button
                type="button"
                onClick={() => setVerifyTarget(null)}
                aria-label="Close verify modal"
              >
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              {verifyTarget.title} — uploaded by {verifyTarget.uploader_name}
              {verifyTarget.uploader_role ? ` (${verifyTarget.uploader_role})` : ""}.
            </p>
            <div className="space-y-1">
              <label
                htmlFor="verify-resource-note"
                className="text-xs font-medium text-slate-700 dark:text-slate-300 block"
              >
                Optional Verification Note ({verifyNote.length}/500)
              </label>
              <textarea
                id="verify-resource-note"
                rows={3}
                maxLength={500}
                value={verifyNote}
                onChange={(e) => setVerifyNote(e.target.value)}
                placeholder="Optional note confirming quality or syllabus relevance"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setVerifyTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={verifyMutation.isPending}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {verifyMutation.isPending ? "Verifying..." : "Confirm Verify"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Authenticated PDF Preview Modal */}
      {previewTitle && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/70 p-4">
          <div className="w-full max-w-4xl h-[85vh] rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-col overflow-hidden shadow-xl">
            <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-semibold truncate">{previewTitle}</h3>
              <button type="button" onClick={closePreview} aria-label="Close preview">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="flex-1 bg-slate-100 dark:bg-slate-950">
              {previewLoading ? (
                <div className="h-full flex items-center justify-center text-sm text-slate-500">
                  Loading PDF preview...
                </div>
              ) : previewUrl ? (
                <iframe
                  src={previewUrl}
                  title="Academic Resource PDF Preview"
                  className="w-full h-full border-0"
                />
              ) : null}
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
}
