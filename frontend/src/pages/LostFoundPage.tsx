import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Check,
  MessageSquare,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import { AuthImage } from "../components/AuthImage";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  createLostFoundItem,
  decideLostFoundClaim,
  deleteLostFoundItem,
  flagSuspiciousClaim,
  listAdminDisputes,
  listClaimMessages,
  listIncomingLostFoundClaims,
  listLostFoundItems,
  listMyLostFoundClaims,
  postClaimMessage,
  resolveAdminDispute,
  resolveLostFoundClaim,
  submitLostFoundClaim,
} from "../services/lostFoundService";
import {
  LOST_FOUND_CATEGORIES,
  type LostFoundCategory,
  type LostFoundClaim,
  type LostFoundItem,
  type LostFoundType,
} from "../types/lostFound";

type TabKey = "browse" | "mine" | "incoming" | "outgoing" | "disputes";

const BADGE_STYLE: Record<string, string> = {
  LOST: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  FOUND: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  OPEN: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300",
  CLAIM_PENDING: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  PENDING: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  VERIFIED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  RESOLVED: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300",
  DISPUTED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  REJECTED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
};

export function LostFoundPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMINISTRATOR";

  const [tab, setTab] = useState<TabKey>("browse");
  const [searchQ, setSearchQ] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Report modal state
  const [showCreate, setShowCreate] = useState(false);
  const [reportType, setReportType] = useState<LostFoundType>("LOST");
  const [itemName, setItemName] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<LostFoundCategory>("ELECTRONICS");
  const [incidentDate, setIncidentDate] = useState(new Date().toISOString().slice(0, 10));
  const [locationHint, setLocationHint] = useState("");
  const [verificationPrompt, setVerificationPrompt] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);

  // Claim, flag, and chat modal state
  const [claimTarget, setClaimTarget] = useState<LostFoundItem | null>(null);
  const [claimAnswer, setClaimAnswer] = useState("");
  const [flagTarget, setFlagTarget] = useState<LostFoundClaim | null>(null);
  const [flagReason, setFlagReason] = useState("");
  const [chatClaim, setChatClaim] = useState<LostFoundClaim | null>(null);
  const [msgText, setMsgText] = useState("");

  const { data: items = [], isLoading: loadingItems } = useQuery({
    queryKey: ["lost-found", "browse", searchQ, typeFilter, catFilter],
    queryFn: () =>
      listLostFoundItems({ q: searchQ, report_type: typeFilter, category: catFilter }),
    enabled: tab === "browse",
  });

  const { data: myItems = [] } = useQuery({
    queryKey: ["lost-found", "mine"],
    queryFn: () => listLostFoundItems({ reporter_id: "me" }),
    enabled: tab === "mine",
  });

  const { data: incomingClaims = [] } = useQuery({
    queryKey: ["lost-found", "incoming"],
    queryFn: listIncomingLostFoundClaims,
    enabled: tab === "incoming",
  });

  const { data: myClaims = [] } = useQuery({
    queryKey: ["lost-found", "outgoing"],
    queryFn: listMyLostFoundClaims,
    enabled: tab === "outgoing",
  });

  const { data: disputes = [] } = useQuery({
    queryKey: ["lost-found", "disputes"],
    queryFn: listAdminDisputes,
    enabled: tab === "disputes" && isAdmin,
  });

  const { data: chatMessages = [] } = useQuery({
    queryKey: ["lost-found", "chat", chatClaim?.id],
    queryFn: () => listClaimMessages(chatClaim!.id),
    enabled: Boolean(chatClaim),
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["lost-found"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const createMutation = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("report_type", reportType);
      form.append("item_name", itemName);
      form.append("description", description);
      form.append("category", category);
      form.append("incident_date", incidentDate);
      form.append("location_hint", locationHint);
      if (verificationPrompt) form.append("verification_prompt", verificationPrompt);
      if (imageFile) form.append("image", imageFile);
      return createLostFoundItem(form);
    },
    onSuccess: () => {
      setShowCreate(false);
      setItemName("");
      setDescription("");
      setLocationHint("");
      setVerificationPrompt("");
      setImageFile(null);
      setFeedback({ type: "success", text: "Lost/Found report published." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Failed to publish report.") }),
  });

  const claimMutation = useMutation({
    mutationFn: () => submitLostFoundClaim(claimTarget!.id, claimAnswer),
    onSuccess: () => {
      setClaimTarget(null);
      setClaimAnswer("");
      setFeedback({ type: "success", text: "Claim submitted for verification." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Claim submission failed.") }),
  });

  const flagMutation = useMutation({
    mutationFn: () => flagSuspiciousClaim(flagTarget!.id, flagReason),
    onSuccess: () => {
      setFlagTarget(null);
      setFlagReason("");
      setFeedback({
        type: "success",
        text: "Claim flagged as suspicious and escalated to Administration.",
      });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Could not flag claim.") }),
  });

  const sendMsgMutation = useMutation({
    mutationFn: () => postClaimMessage(chatClaim!.id, msgText),
    onSuccess: () => {
      setMsgText("");
      queryClient.invalidateQueries({ queryKey: ["lost-found", "chat", chatClaim?.id] });
    },
  });

  const handleCreateSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    createMutation.mutate();
  };

  return (
    <AppLayout title="Lost and Found">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Report lost or found items across campus. Personal contact details stay protected.
          </p>
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" />
            Report Lost / Found Item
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
              ["browse", "All Reports"],
              ["mine", "My Reports"],
              ["incoming", "Incoming Claims"],
              ["outgoing", "My Claims"],
              ...(isAdmin ? [["disputes", "Disputes & Moderation"]] : []),
            ] as [TabKey, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                tab === key
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* BROWSE TAB */}
        {tab === "browse" && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search item name, description, or location..."
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
                />
              </div>
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">Lost &amp; Found</option>
                <option value="LOST">Lost Only</option>
                <option value="FOUND">Found Only</option>
              </select>
              <select
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Categories</option>
                {Object.entries(LOST_FOUND_CATEGORIES).map(([val, label]) => (
                  <option key={val} value={val}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            {loadingItems ? (
              <p className="text-sm text-slate-500 py-8 text-center">Loading reports...</p>
            ) : items.length === 0 ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
                No matching lost or found reports.
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {items.map((item) => (
                  <article
                    key={item.id}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm flex flex-col"
                  >
                    {item.image_url && (
                      <AuthImage
                        apiPath={item.image_url}
                        alt={item.item_name}
                        className="w-full h-40 object-cover border-b border-slate-200 dark:border-slate-800"
                      />
                    )}
                    <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                      <div>
                        <div className="flex items-center justify-between gap-2 text-[11px] font-semibold">
                          <span
                            className={`rounded-full px-2 py-0.5 ${
                              BADGE_STYLE[item.report_type] || ""
                            }`}
                          >
                            {item.report_type}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 ${BADGE_STYLE[item.status] || ""}`}
                          >
                            {item.status}
                          </span>
                        </div>
                        <h3 className="mt-2 font-semibold text-base">{item.item_name}</h3>
                        <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                          {item.description}
                        </p>
                      </div>

                      <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1.5 text-xs">
                        <p className="text-slate-500">
                          {LOST_FOUND_CATEGORIES[item.category]} • {item.incident_date}
                        </p>
                        <p className="text-slate-500">Location: {item.location_hint}</p>
                        {item.reporter_id !== user?.id &&
                          (item.status === "OPEN" || item.status === "CLAIM_PENDING") && (
                            <button
                              type="button"
                              onClick={() => setClaimTarget(item)}
                              className="mt-2 w-full rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700"
                            >
                              {item.report_type === "FOUND" ? "Claim Ownership" : "I Found This"}
                            </button>
                          )}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {/* MY REPORTS TAB */}
        {tab === "mine" && (
          <div className="space-y-3">
            {myItems.length === 0 ? (
              <p className="text-sm text-slate-500">You have not posted any reports yet.</p>
            ) : (
              myItems.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">{item.item_name}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          BADGE_STYLE[item.status] || ""
                        }`}
                      >
                        {item.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {item.report_type} • {item.location_hint} • {item.incident_date}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => deleteLostFoundItem(item.id).then(invalidateAll)}
                    className="rounded-lg border border-rose-200 dark:border-rose-900 px-2.5 py-1.5 text-rose-600 dark:text-rose-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        )}

        {/* INCOMING CLAIMS TAB */}
        {tab === "incoming" && (
          <div className="space-y-3">
            {incomingClaims.length === 0 ? (
              <p className="text-sm text-slate-500">No claims received on your reports.</p>
            ) : (
              incomingClaims.map((c) => (
                <div
                  key={c.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">{c.item_name}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          BADGE_STYLE[c.status] || ""
                        }`}
                      >
                        {c.status}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-2 text-xs">
                      <button
                        type="button"
                        onClick={() => setChatClaim(c)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-2.5 py-1.5 font-medium"
                      >
                        <MessageSquare className="w-3.5 h-3.5" /> Messages
                      </button>
                      {c.status === "PENDING" && (
                        <>
                          <button
                            type="button"
                            onClick={() =>
                              decideLostFoundClaim(c.id, "VERIFY").then(invalidateAll)
                            }
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 font-medium text-white"
                          >
                            <Check className="w-3.5 h-3.5" /> Verify
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              decideLostFoundClaim(c.id, "REJECT").then(invalidateAll)
                            }
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-300 px-2.5 py-1.5 font-medium text-rose-600"
                          >
                            <X className="w-3.5 h-3.5" /> Reject
                          </button>
                        </>
                      )}
                      {(c.status === "PENDING" || c.status === "VERIFIED") && (
                        <>
                          <button
                            type="button"
                            onClick={() => resolveLostFoundClaim(c.id).then(invalidateAll)}
                            className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 font-medium text-white"
                          >
                            <ShieldCheck className="w-3.5 h-3.5" /> Mark Resolved
                          </button>
                          <button
                            type="button"
                            onClick={() => setFlagTarget(c)}
                            className="inline-flex items-center gap-1 rounded-lg border border-amber-300 px-2.5 py-1.5 font-medium text-amber-700 dark:text-amber-300"
                          >
                            <AlertTriangle className="w-3.5 h-3.5" /> Flag Suspicious
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-400">
                    <strong>{c.claimant_name || "Campus User"}:</strong> {c.verification_answer}
                  </p>
                </div>
              ))
            )}
          </div>
        )}

        {/* MY CLAIMS TAB */}
        {tab === "outgoing" && (
          <div className="space-y-3">
            {myClaims.length === 0 ? (
              <p className="text-sm text-slate-500">You have not submitted any claims yet.</p>
            ) : (
              myClaims.map((c) => (
                <div
                  key={c.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">{c.item_name}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          BADGE_STYLE[c.status] || ""
                        }`}
                      >
                        {c.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-1">{c.verification_answer}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setChatClaim(c)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium"
                  >
                    <MessageSquare className="w-3.5 h-3.5" /> Protected Chat
                  </button>
                </div>
              ))
            )}
          </div>
        )}

        {/* ADMIN DISPUTES TAB */}
        {tab === "disputes" && isAdmin && (
          <div className="space-y-3">
            {disputes.length === 0 ? (
              <p className="text-sm text-slate-500">No suspicious claims or disputes open.</p>
            ) : (
              disputes.map((d) => (
                <div
                  key={d.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-rose-500" />
                      <span className="font-semibold text-sm">{d.item_name}</span>
                      <span className="text-xs text-slate-500">({d.status})</span>
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-400">
                      Reason: {d.suspicious_reason || "Flagged for dispute review"}
                    </p>
                  </div>
                  {d.status === "DISPUTED" && (
                    <div className="flex flex-wrap gap-2 text-xs">
                      <button
                        type="button"
                        onClick={() =>
                          resolveAdminDispute(d.id, "DISMISS_CLAIM").then(invalidateAll)
                        }
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white"
                      >
                        Dismiss Claim &amp; Reopen
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          resolveAdminDispute(d.id, "REMOVE_ITEM").then(invalidateAll)
                        }
                        className="rounded-lg bg-rose-600 px-3 py-1.5 font-medium text-white"
                      >
                        Remove Item
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {/* CREATE REPORT MODAL */}
        {showCreate && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={handleCreateSubmit}
              className="w-full max-w-lg rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Report Lost or Found Item</h2>
                <button type="button" onClick={() => setShowCreate(false)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {(["LOST", "FOUND"] as LostFoundType[]).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setReportType(t)}
                    className={`rounded-lg py-2 text-xs font-semibold border ${
                      reportType === t
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "border-slate-300 dark:border-slate-700"
                    }`}
                  >
                    {t === "LOST" ? "I Lost an Item" : "I Found an Item"}
                  </button>
                ))}
              </div>
              <input
                type="text"
                required
                placeholder="Item Name"
                value={itemName}
                onChange={(e) => setItemName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <textarea
                required
                rows={3}
                placeholder="Describe the item (avoid exposing unique serials if FOUND)"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div className="grid gap-3 sm:grid-cols-2">
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as LostFoundCategory)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                >
                  {Object.entries(LOST_FOUND_CATEGORIES).map(([val, label]) => (
                    <option key={val} value={val}>
                      {label}
                    </option>
                  ))}
                </select>
                <input
                  type="date"
                  required
                  value={incidentDate}
                  onChange={(e) => setIncidentDate(e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                />
              </div>
              <input
                type="text"
                required
                placeholder="Approximate Location (e.g. Library 2nd Floor)"
                value={locationHint}
                onChange={(e) => setLocationHint(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Verification Question for Claimants (optional)"
                value={verificationPrompt}
                onChange={(e) => setVerificationPrompt(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                onChange={(e) => setImageFile(e.target.files?.[0] || null)}
                className="text-xs"
              />
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                {createMutation.isPending ? "Submitting..." : "Publish Report"}
              </button>
            </form>
          </div>
        )}

        {/* CLAIM MODAL */}
        {claimTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                claimMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">
                  {claimTarget.report_type === "FOUND" ? "Verify Ownership" : "Report Found Item"}
                </h2>
                <button type="button" onClick={() => setClaimTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              {claimTarget.verification_prompt && (
                <p className="rounded-lg bg-indigo-50 dark:bg-indigo-950/40 p-3 text-xs text-indigo-800 dark:text-indigo-200">
                  <strong>Prompt:</strong> {claimTarget.verification_prompt}
                </p>
              )}
              <textarea
                required
                rows={3}
                placeholder="Provide identifying proof or handoff details..."
                value={claimAnswer}
                onChange={(e) => setClaimAnswer(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={claimMutation.isPending}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white"
              >
                Submit Claim
              </button>
            </form>
          </div>
        )}

        {/* FLAG SUSPICIOUS CLAIM MODAL */}
        {flagTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                flagMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Flag Suspicious Claim</h2>
                <button type="button" onClick={() => setFlagTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <textarea
                required
                rows={3}
                placeholder="Why is this claim suspicious?"
                value={flagReason}
                onChange={(e) => setFlagReason(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white"
              >
                Flag for Admin Review
              </button>
            </form>
          </div>
        )}

        {/* PROTECTED CHAT MODAL */}
        {chatClaim && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <div className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-xl flex flex-col max-h-[80vh]">
              <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800">
                <div>
                  <h2 className="text-sm font-semibold">Protected Claim Thread</h2>
                  <p className="text-[11px] text-slate-500">{chatClaim.item_name}</p>
                </div>
                <button type="button" onClick={() => setChatClaim(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto py-3 space-y-2 min-h-[160px]">
                {chatMessages.length === 0 ? (
                  <p className="text-xs text-slate-500 text-center py-6">
                    No messages yet. Coordinate verification or safe campus handoff here.
                  </p>
                ) : (
                  chatMessages.map((m) => (
                    <div
                      key={m.id}
                      className={`rounded-lg px-3 py-2 text-xs ${
                        m.sender_id === user?.id
                          ? "bg-indigo-50 dark:bg-indigo-950/60 ml-8"
                          : "bg-slate-100 dark:bg-slate-800 mr-8"
                      }`}
                    >
                      <p className="font-semibold text-[11px]">{m.sender_name}</p>
                      <p className="mt-0.5">{m.body}</p>
                    </div>
                  ))
                )}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (msgText.trim()) sendMsgMutation.mutate();
                }}
                className="pt-3 border-t border-slate-200 dark:border-slate-800 flex gap-2"
              >
                <input
                  type="text"
                  placeholder="Write a message..."
                  value={msgText}
                  onChange={(e) => setMsgText(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-xs"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-white hover:bg-indigo-700"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
