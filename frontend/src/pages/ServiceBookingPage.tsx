import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Ban,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Eye,
  FileDown,
  Plus,
  Search,
  Settings,
  X,
  XCircle,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  approveServiceRequest,
  cancelServiceRequest,
  createCatalogueService,
  downloadServiceLetter,
  fetchServiceLetterObjectUrl,
  listCatalogue,
  listServiceRequests,
  rejectServiceRequest,
  submitServiceRequest,
  updateCatalogueService,
} from "../services/serviceBookingService";
import {
  SERVICE_CATEGORY_LABELS,
  type CampusService,
  type ServiceCategory,
  type ServiceRequest,
} from "../types/serviceBooking";

type ActiveTab = "mine" | "department" | "all" | "catalogue";

const STATUS_STYLE: Record<string, string> = {
  PENDING: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  APPROVED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  REJECTED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  CANCELLED: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300",
};

export function ServiceBookingPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isStudent = user?.role === "STUDENT";
  const isAdmin = user?.role === "ADMINISTRATOR";
  const isHod = user?.role === "FACULTY" && user?.designation === "HOD";
  const isLecturer = user?.role === "FACULTY" && !isHod;

  const defaultTab: ActiveTab = isAdmin ? "all" : isHod ? "department" : "mine";
  const [activeTab, setActiveTab] = useState<ActiveTab>(defaultTab);
  const [statusFilter, setStatusFilter] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Student submit modal
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [organizingTeam, setOrganizingTeam] = useState("");
  const [purpose, setPurpose] = useState("");
  const [eventDescription, setEventDescription] = useState("");
  const [eventDate, setEventDate] = useState("");
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("12:00");
  const [venue, setVenue] = useState("");
  const [additionalRequirements, setAdditionalRequirements] = useState("");
  const [selectedServiceIds, setSelectedServiceIds] = useState<number[]>([]);
  const [letterFile, setLetterFile] = useState<File | null>(null);

  // HOD approve / reject modals
  const [approveTarget, setApproveTarget] = useState<ServiceRequest | null>(null);
  const [approveNote, setApproveNote] = useState("");
  const [rejectTarget, setRejectTarget] = useState<ServiceRequest | null>(null);
  const [rejectReason, setRejectReason] = useState("");

  // Student cancel modal
  const [cancelTarget, setCancelTarget] = useState<ServiceRequest | null>(null);
  const [cancelNote, setCancelNote] = useState("");

  // Authenticated PDF preview modal
  const [previewTitle, setPreviewTitle] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  // Admin catalogue create/edit modal
  const [showServiceModal, setShowServiceModal] = useState(false);
  const [editingService, setEditingService] = useState<CampusService | null>(null);
  const [svcName, setSvcName] = useState("");
  const [svcCategory, setSvcCategory] = useState<ServiceCategory>("VENUE");
  const [svcDescription, setSvcDescription] = useState("");

  useEffect(() => {
    return () => {
      if (previewUrl) window.URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const requestScope: "mine" | "department" | "all" =
    activeTab === "department" ? "department" : activeTab === "all" ? "all" : "mine";

  const { data: requests = [], isLoading: requestsLoading } = useQuery({
    queryKey: ["service-requests", requestScope, statusFilter, searchQ],
    queryFn: () =>
      listServiceRequests({
        scope: requestScope,
        status: statusFilter || undefined,
        q: searchQ || undefined,
      }),
    enabled: !isLecturer && activeTab !== "catalogue",
  });

  const { data: activeCatalogue = [] } = useQuery({
    queryKey: ["service-catalogue", "active"],
    queryFn: () => listCatalogue(false),
    enabled: isStudent || showCreate,
  });

  const { data: adminCatalogue = [], isLoading: catalogueLoading } = useQuery({
    queryKey: ["service-catalogue", "admin"],
    queryFn: () => listCatalogue(true),
    enabled: isAdmin && activeTab === "catalogue",
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["service-requests"] });
    queryClient.invalidateQueries({ queryKey: ["service-catalogue"] });
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const resetCreateForm = () => {
    setTitle("");
    setOrganizingTeam("");
    setPurpose("");
    setEventDescription("");
    setEventDate("");
    setStartTime("09:00");
    setEndTime("12:00");
    setVenue("");
    setAdditionalRequirements("");
    setSelectedServiceIds([]);
    setLetterFile(null);
  };

  const createMutation = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("title", title.trim());
      form.append("organizing_team", organizingTeam.trim());
      form.append("purpose", purpose.trim());
      form.append("event_description", eventDescription.trim());
      form.append("event_date", eventDate);
      form.append("start_time", startTime);
      form.append("end_time", endTime);
      if (venue.trim()) form.append("venue", venue.trim());
      if (additionalRequirements.trim()) {
        form.append("additional_requirements", additionalRequirements.trim());
      }
      form.append("service_ids", JSON.stringify(selectedServiceIds));
      if (letterFile) form.append("request_letter", letterFile);
      return submitServiceRequest(form);
    },
    onSuccess: () => {
      setFeedback({
        type: "success",
        text: "Service request submitted and routed to your department HOD.",
      });
      setShowCreate(false);
      resetCreateForm();
      invalidateAll();
    },
    onError: (err) => setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed. Please try again.") }),
  });

  const approveMutation = useMutation({
    mutationFn: () => approveServiceRequest(approveTarget!.id, approveNote.trim()),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Service request approved." });
      setApproveTarget(null);
      setApproveNote("");
      invalidateAll();
    },
    onError: (err) => setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed. Please try again.") }),
  });

  const rejectMutation = useMutation({
    mutationFn: () => rejectServiceRequest(rejectTarget!.id, rejectReason.trim()),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Service request rejected and student notified." });
      setRejectTarget(null);
      setRejectReason("");
      invalidateAll();
    },
    onError: (err) => setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed. Please try again.") }),
  });

  const cancelMutation = useMutation({
    mutationFn: () => cancelServiceRequest(cancelTarget!.id, cancelNote.trim()),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Service request cancelled." });
      setCancelTarget(null);
      setCancelNote("");
      invalidateAll();
    },
    onError: (err) => setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed. Please try again.") }),
  });

  const saveServiceMutation = useMutation({
    mutationFn: () =>
      editingService
        ? updateCatalogueService(editingService.id, {
            name: svcName.trim(),
            category: svcCategory,
            description: svcDescription.trim(),
          })
        : createCatalogueService({
            name: svcName.trim(),
            category: svcCategory,
            description: svcDescription.trim(),
          }),
    onSuccess: () => {
      setFeedback({
        type: "success",
        text: editingService ? "Service updated." : "Service added to catalogue.",
      });
      setShowServiceModal(false);
      setEditingService(null);
      invalidateAll();
    },
    onError: (err) => setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed. Please try again.") }),
  });

  const toggleServiceActiveMutation = useMutation({
    mutationFn: (svc: CampusService) =>
      updateCatalogueService(svc.id, { is_active: !svc.is_active }),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Service availability updated." });
      invalidateAll();
    },
    onError: (err) => setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed. Please try again.") }),
  });

  const toggleServiceSelection = (id: number) => {
    setSelectedServiceIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handlePreviewPdf = async (req: ServiceRequest) => {
    setPreviewLoading(true);
    setPreviewTitle(`${req.title} — ${req.letter_original_name}`);
    try {
      if (previewUrl) window.URL.revokeObjectURL(previewUrl);
      const url = await fetchServiceLetterObjectUrl(req.letter_url);
      setPreviewUrl(url);
    } catch (err) {
      setPreviewTitle(null);
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Failed to load PDF preview.") });
    } finally {
      setPreviewLoading(false);
    }
  };

  const closePreview = () => {
    if (previewUrl) window.URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setPreviewTitle(null);
  };

  const handleCreateSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    if (selectedServiceIds.length === 0) {
      setFeedback({
        type: "error",
        text: "Please select at least one campus service or facility.",
      });
      return;
    }
    if (!letterFile) {
      setFeedback({
        type: "error",
        text: "Please attach your formal request letter in PDF format.",
      });
      return;
    }
    createMutation.mutate();
  };

  const handleRejectSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!rejectReason.trim()) {
      setFeedback({
        type: "error",
        text: "A rejection reason is required before confirming rejection.",
      });
      return;
    }
    rejectMutation.mutate();
  };

  const pendingCount = requests.filter((r) => r.status === "PENDING").length;
  const approvedCount = requests.filter((r) => r.status === "APPROVED").length;
  const rejectedCount = requests.filter((r) => r.status === "REJECTED").length;

  return (
    <AppLayout title="Campus Service Booking">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <ClipboardCheck className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
              Campus Service Booking
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-0.5">
              {isHod
                ? "Review formal department requests, preview PDF letters, and approve or reject directly."
                : isAdmin
                ? "Read-only oversight of all campus service requests and configurable service catalogue."
                : "Submit formal requests for seminar halls, auditoriums, labs, and AV equipment directly to your HOD."}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {isStudent && (
              <button
                type="button"
                onClick={() => {
                  setFeedback(null);
                  setShowCreate(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                <Plus className="w-4 h-4" />
                New Service Request
              </button>
            )}
            {isAdmin && activeTab === "catalogue" && (
              <button
                type="button"
                onClick={() => {
                  setEditingService(null);
                  setSvcName("");
                  setSvcCategory("VENUE");
                  setSvcDescription("");
                  setShowServiceModal(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                <Plus className="w-4 h-4" />
                Add Service
              </button>
            )}
          </div>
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

        {isLecturer ? (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-sm text-slate-600 dark:text-slate-300">
            Campus Service Booking follows a single-stage student-to-HOD approval workflow. Only
            students submit requests, and only each department&apos;s active HOD approves or
            rejects them.
          </div>
        ) : (
          <>
            {/* Navigation Tabs */}
            <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
              {isStudent && (
                <button
                  type="button"
                  onClick={() => setActiveTab("mine")}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                    activeTab === "mine"
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  My Requests
                </button>
              )}
              {isHod && (
                <button
                  type="button"
                  onClick={() => setActiveTab("department")}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                    activeTab === "department"
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  Department Requests
                </button>
              )}
              {isAdmin && (
                <>
                  <button
                    type="button"
                    onClick={() => setActiveTab("all")}
                    className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                      activeTab === "all"
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                    }`}
                  >
                    All Requests
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab("catalogue")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
                      activeTab === "catalogue"
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                    }`}
                  >
                    <Settings className="w-3.5 h-3.5" />
                    Service Catalogue
                  </button>
                </>
              )}
            </div>

            {activeTab === "catalogue" && isAdmin ? (
              catalogueLoading ? (
                <p className="text-sm text-slate-500">Loading service catalogue...</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {adminCatalogue.map((svc) => (
                    <div
                      key={svc.id}
                      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-col justify-between gap-3"
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="font-semibold text-sm">{svc.name}</h3>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                              svc.is_active
                                ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                                : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                            }`}
                          >
                            {svc.is_active ? "Active" : "Inactive"}
                          </span>
                        </div>
                        <p className="text-xs text-indigo-600 dark:text-indigo-400 mt-0.5">
                          {SERVICE_CATEGORY_LABELS[svc.category]}
                        </p>
                        {svc.description && (
                          <p className="text-xs text-slate-600 dark:text-slate-400 mt-2">
                            {svc.description}
                          </p>
                        )}
                      </div>
                      <div className="flex items-center gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingService(svc);
                            setSvcName(svc.name);
                            setSvcCategory(svc.category);
                            setSvcDescription(svc.description || "");
                            setShowServiceModal(true);
                          }}
                          className="rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => toggleServiceActiveMutation.mutate(svc)}
                          className="rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                        >
                          {svc.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : (
              <>
                {isHod && !statusFilter && !searchQ && (
                  <div className="grid grid-cols-3 gap-3">
                    <div className="rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50/60 dark:bg-amber-950/40 p-3">
                      <p className="text-xs text-amber-700 dark:text-amber-300 font-medium">
                        Pending
                      </p>
                      <p className="text-2xl font-bold mt-0.5">{pendingCount}</p>
                    </div>
                    <div className="rounded-xl border border-emerald-200 dark:border-emerald-900 bg-emerald-50/60 dark:bg-emerald-950/40 p-3">
                      <p className="text-xs text-emerald-700 dark:text-emerald-300 font-medium">
                        Approved
                      </p>
                      <p className="text-2xl font-bold mt-0.5">{approvedCount}</p>
                    </div>
                    <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50/60 dark:bg-rose-950/40 p-3">
                      <p className="text-xs text-rose-700 dark:text-rose-300 font-medium">
                        Rejected
                      </p>
                      <p className="text-2xl font-bold mt-0.5">{rejectedCount}</p>
                    </div>
                  </div>
                )}

                {/* Search & status filter */}
                <div className="flex flex-wrap gap-3">
                  <div className="relative flex-1 min-w-[200px]">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={searchQ}
                      onChange={(e) => setSearchQ(e.target.value)}
                      placeholder="Search by event title, purpose, team, or venue..."
                      className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
                    />
                  </div>
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    aria-label="Filter by status"
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
                  >
                    <option value="">All Statuses</option>
                    <option value="PENDING">Pending</option>
                    <option value="APPROVED">Approved</option>
                    <option value="REJECTED">Rejected</option>
                    <option value="CANCELLED">Cancelled</option>
                  </select>
                </div>

                {requestsLoading ? (
                  <p className="text-sm text-slate-500">Loading service requests...</p>
                ) : requests.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-8 text-center text-sm text-slate-500 dark:text-slate-400">
                    No service requests found for this view.
                  </div>
                ) : (
                  <div className="space-y-4">
                    {requests.map((req) => (
                      <article
                        key={req.id}
                        className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-base font-semibold">{req.title}</h3>
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                  STATUS_STYLE[req.status] || STATUS_STYLE.PENDING
                                }`}
                              >
                                {req.status}
                              </span>
                            </div>
                            <p className="text-xs text-slate-500 dark:text-slate-400">
                              {req.requester_name}
                              {req.requester_student_id ? ` (${req.requester_student_id})` : ""}
                              {req.department ? ` • ${req.department.code}` : ""}
                              {req.assigned_hod_name ? ` • HOD: ${req.assigned_hod_name}` : ""}
                            </p>
                          </div>

                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() => handlePreviewPdf(req)}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              Preview Letter
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                downloadServiceLetter(req.letter_url, req.letter_original_name)
                              }
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                            >
                              <FileDown className="w-3.5 h-3.5" />
                              Download PDF
                            </button>
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
                          <div className="space-y-1">
                            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                              Purpose &amp; Team
                            </p>
                            <p className="font-medium">{req.purpose}</p>
                            <p className="text-xs text-slate-600 dark:text-slate-400">
                              Organizing team: {req.organizing_team}
                            </p>
                            <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                              {req.event_description}
                            </p>
                          </div>
                          <div className="space-y-1">
                            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                              Schedule &amp; Venue
                            </p>
                            <p className="flex items-center gap-1.5 text-xs">
                              <Calendar className="w-3.5 h-3.5 text-indigo-500" />
                              {req.event_date} • {req.start_time} – {req.end_time}
                            </p>
                            {req.venue && (
                              <p className="text-xs text-slate-600 dark:text-slate-400">
                                Venue: {req.venue}
                              </p>
                            )}
                            <div className="flex flex-wrap gap-1.5 pt-1">
                              {req.services.map((s) => (
                                <span
                                  key={s.id}
                                  className="rounded-md bg-indigo-50 dark:bg-indigo-950/70 text-indigo-700 dark:text-indigo-300 px-2 py-0.5 text-[11px] font-medium"
                                >
                                  {s.name}
                                </span>
                              ))}
                            </div>
                          </div>
                        </div>

                        {req.additional_requirements && (
                          <p className="text-xs text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-950 rounded-lg px-3 py-2">
                            <span className="font-semibold">Additional requirements:</span>{" "}
                            {req.additional_requirements}
                          </p>
                        )}

                        {req.status === "REJECTED" && req.rejection_reason && (
                          <div className="rounded-lg border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/50 px-3 py-2 text-xs text-rose-800 dark:text-rose-200">
                            <span className="font-semibold">Rejection reason:</span>{" "}
                            {req.rejection_reason}
                          </div>
                        )}

                        <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400">
                          <span className="flex items-center gap-1">
                            <Clock className="w-3.5 h-3.5" />
                            Submitted:{" "}
                            {req.created_at ? new Date(req.created_at).toLocaleString() : "—"}
                            {req.decided_at
                              ? ` • Decided by ${req.decided_by_name || "HOD"} on ${new Date(
                                  req.decided_at
                                ).toLocaleString()}`
                              : ""}
                          </span>

                          <div className="flex items-center gap-2">
                            {isHod && req.status === "PENDING" && (
                              <>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setApproveNote("");
                                    setApproveTarget(req);
                                  }}
                                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                                >
                                  <CheckCircle2 className="w-3.5 h-3.5" />
                                  Approve
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setRejectReason("");
                                    setRejectTarget(req);
                                  }}
                                  className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700"
                                >
                                  <XCircle className="w-3.5 h-3.5" />
                                  Reject
                                </button>
                              </>
                            )}
                            {isStudent &&
                              req.requester_id === user?.id &&
                              req.status === "PENDING" && (
                                <button
                                  type="button"
                                  onClick={() => {
                                    setCancelNote("");
                                    setCancelTarget(req);
                                  }}
                                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                                >
                                  <Ban className="w-3.5 h-3.5" />
                                  Cancel Request
                                </button>
                              )}
                          </div>
                        </div>

                        {req.history && req.history.length > 0 && (
                          <details className="text-xs">
                            <summary className="cursor-pointer font-medium text-indigo-600 dark:text-indigo-400">
                              View approval history ({req.history.length})
                            </summary>
                            <ul className="mt-2 space-y-1 border-l-2 border-slate-200 dark:border-slate-700 pl-3">
                              {req.history.map((h) => (
                                <li key={h.id} className="text-slate-600 dark:text-slate-400">
                                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                                    {h.to_status}
                                  </span>{" "}
                                  by {h.actor_name}
                                  {h.note ? ` — ${h.note}` : ""}
                                  {h.created_at
                                    ? ` (${new Date(h.created_at).toLocaleString()})`
                                    : ""}
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}
                      </article>
                    ))}
                  </div>
                )}
              </>
            )}
          </>
        )}
      </div>

      {/* Student Create Request Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">New Campus Service Request</h3>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                aria-label="Close modal"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
              This request is automatically routed to your department&apos;s active HOD (
              {user?.department?.code || "Your Department"}). Attach a formal PDF request letter
              addressed to your HOD (max 5 MB).
            </p>
            <form onSubmit={handleCreateSubmit} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">
                    Event / Request Title *
                  </label>
                  <input
                    required
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Cloud Computing Workshop"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Organizing Team *</label>
                  <input
                    required
                    value={organizingTeam}
                    onChange={(e) => setOrganizingTeam(e.target.value)}
                    placeholder="e.g. CSE Coding Club"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Purpose *</label>
                <input
                  required
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                  placeholder="Brief purpose of the event or activity"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Event Description *</label>
                <textarea
                  required
                  rows={3}
                  value={eventDescription}
                  onChange={(e) => setEventDescription(e.target.value)}
                  placeholder="Describe the agenda, expected participants, and schedule details"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Proposed Event Date *</label>
                  <input
                    type="date"
                    required
                    value={eventDate}
                    onChange={(e) => setEventDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Start Time *</label>
                  <input
                    type="time"
                    required
                    value={startTime}
                    onChange={(e) => setStartTime(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">End Time *</label>
                  <input
                    type="time"
                    required
                    value={endTime}
                    onChange={(e) => setEndTime(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">
                  Required Facilities / Services *
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-48 overflow-y-auto rounded-lg border border-slate-200 dark:border-slate-700 p-3">
                  {activeCatalogue.map((svc) => (
                    <label
                      key={svc.id}
                      className="flex items-start gap-2 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={selectedServiceIds.includes(svc.id)}
                        onChange={() => toggleServiceSelection(svc.id)}
                        className="mt-0.5 rounded border-slate-300"
                      />
                      <span>
                        <span className="font-medium">{svc.name}</span>{" "}
                        <span className="text-slate-400">
                          ({SERVICE_CATEGORY_LABELS[svc.category]})
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Venue (optional)</label>
                  <input
                    value={venue}
                    onChange={(e) => setVenue(e.target.value)}
                    placeholder="e.g. Main Block, 2nd Floor"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">
                    Formal Request Letter (PDF only, max 5 MB) *
                  </label>
                  <input
                    type="file"
                    accept="application/pdf,.pdf"
                    required
                    onChange={(e) => setLetterFile(e.target.files?.[0] || null)}
                    className="w-full text-xs file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-indigo-700"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">
                  Additional Requirements (optional)
                </label>
                <textarea
                  rows={2}
                  value={additionalRequirements}
                  onChange={(e) => setAdditionalRequirements(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {createMutation.isPending ? "Submitting..." : "Submit Request"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* HOD Approve Modal */}
      {approveTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl">
            <h3 className="text-lg font-semibold mb-1">Approve Service Request</h3>
            <p className="text-xs text-slate-500 mb-4">{approveTarget.title}</p>
            <label className="block text-xs font-medium mb-1">Approval Note (optional)</label>
            <textarea
              rows={3}
              value={approveNote}
              onChange={(e) => setApproveNote(e.target.value)}
              placeholder="Optional instructions or confirmation remarks"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm mb-4"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setApproveTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={approveMutation.isPending}
                onClick={() => approveMutation.mutate()}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {approveMutation.isPending ? "Approving..." : "Confirm Approval"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* HOD Reject Modal */}
      {rejectTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={handleRejectSubmit}
            className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl"
          >
            <h3 className="text-lg font-semibold mb-1">Reject Service Request</h3>
            <p className="text-xs text-slate-500 mb-4">{rejectTarget.title}</p>
            <label className="block text-xs font-medium mb-1">Rejection Reason *</label>
            <textarea
              required
              rows={4}
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Explain why this request is rejected (shown to the student)."
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm mb-4"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRejectTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={rejectMutation.isPending}
                className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700 disabled:opacity-50"
              >
                {rejectMutation.isPending ? "Rejecting..." : "Confirm Rejection"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Student Cancel Modal */}
      {cancelTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl">
            <h3 className="text-lg font-semibold mb-1">Cancel Service Request</h3>
            <p className="text-xs text-slate-500 mb-4">{cancelTarget.title}</p>
            <label className="block text-xs font-medium mb-1">Note (optional)</label>
            <textarea
              rows={3}
              value={cancelNote}
              onChange={(e) => setCancelNote(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm mb-4"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setCancelTarget(null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Keep Request
              </button>
              <button
                type="button"
                disabled={cancelMutation.isPending}
                onClick={() => cancelMutation.mutate()}
                className="rounded-lg bg-slate-900 dark:bg-slate-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                Confirm Cancel
              </button>
            </div>
          </div>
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
                  title="Request Letter PDF Preview"
                  className="w-full h-full border-0"
                />
              ) : null}
            </div>
          </div>
        </div>
      )}

      {/* Admin Add/Edit Service Modal */}
      {showServiceModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              saveServiceMutation.mutate();
            }}
            className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl space-y-4"
          >
            <h3 className="text-lg font-semibold">
              {editingService ? "Edit Campus Service" : "Add Campus Service"}
            </h3>
            <div>
              <label className="block text-xs font-medium mb-1">Service Name *</label>
              <input
                required
                value={svcName}
                onChange={(e) => setSvcName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Category *</label>
              <select
                value={svcCategory}
                onChange={(e) => setSvcCategory(e.target.value as ServiceCategory)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                <option value="VENUE">Venue / Hall</option>
                <option value="FACILITY">Facility / Lab</option>
                <option value="EQUIPMENT">Equipment</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Description (optional)</label>
              <textarea
                rows={3}
                value={svcDescription}
                onChange={(e) => setSvcDescription(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowServiceModal(false)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saveServiceMutation.isPending}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {saveServiceMutation.isPending ? "Saving..." : "Save Service"}
              </button>
            </div>
          </form>
        </div>
      )}
    </AppLayout>
  );
}
