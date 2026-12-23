import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Flag,
  Package,
  Plus,
  RotateCcw,
  Search,
  ShieldAlert,
  Trash2,
  X,
} from "lucide-react";
import { AuthImage } from "../components/AuthImage";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  cancelResourceRequest,
  completeResourceRequest,
  createResource,
  decideResourceRequest,
  deleteResource,
  listIncomingResourceRequests,
  listMyResourceRequests,
  listResourceReports,
  listResources,
  markResourceReturned,
  reportResourceListing,
  requestResource,
  resolveResourceReport,
  updateResource,
} from "../services/resourceService";
import {
  CATEGORY_LABELS,
  type ExchangePreference,
  type ResourceCategory,
  type ResourceCondition,
  type ResourceListing,
} from "../types/resource";

type TabKey = "browse" | "mine" | "incoming" | "outgoing" | "moderation";

const PREFERENCE_LABELS: Record<ExchangePreference, string> = {
  LEND: "Lend",
  EXCHANGE: "Exchange",
  GIVE_AWAY: "Give Away",
};

const STATUS_BADGE: Record<string, string> = {
  AVAILABLE: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  LENT_OUT: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  UNAVAILABLE: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
  REMOVED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  PENDING: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  APPROVED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  REJECTED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  RETURNED: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300",
  COMPLETED: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300",
  CANCELLED: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
};

export function ResourceExchangePage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMINISTRATOR";

  const [tab, setTab] = useState<TabKey>("browse");
  const [searchQ, setSearchQ] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [prefFilter, setPrefFilter] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Create listing modal state
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<ResourceCategory>("BOOKS");
  const [condition, setCondition] = useState<ResourceCondition>("GOOD");
  const [preference, setPreference] = useState<ExchangePreference>("LEND");
  const [pickupLocation, setPickupLocation] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);

  // Request & report modal state
  const [requestTarget, setRequestTarget] = useState<ResourceListing | null>(null);
  const [requestMsg, setRequestMsg] = useState("");
  const [returnDate, setReturnDate] = useState("");
  const [reportTarget, setReportTarget] = useState<ResourceListing | null>(null);
  const [reportReason, setReportReason] = useState("");

  const { data: listings = [], isLoading: loadingBrowse } = useQuery({
    queryKey: ["resources", "browse", searchQ, catFilter, prefFilter],
    queryFn: () =>
      listResources({ q: searchQ, category: catFilter, preference: prefFilter }),
    enabled: tab === "browse",
  });

  const { data: myListings = [] } = useQuery({
    queryKey: ["resources", "mine"],
    queryFn: () => listResources({ owner_id: "me" }),
    enabled: tab === "mine",
  });

  const { data: incomingReqs = [] } = useQuery({
    queryKey: ["resources", "incoming"],
    queryFn: listIncomingResourceRequests,
    enabled: tab === "incoming",
  });

  const { data: myReqs = [] } = useQuery({
    queryKey: ["resources", "outgoing"],
    queryFn: listMyResourceRequests,
    enabled: tab === "outgoing",
  });

  const { data: reports = [] } = useQuery({
    queryKey: ["resources", "reports"],
    queryFn: listResourceReports,
    enabled: tab === "moderation" && isAdmin,
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["resources"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const createMutation = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("title", title);
      form.append("description", description);
      form.append("category", category);
      form.append("condition", condition);
      form.append("preference", preference);
      if (pickupLocation) form.append("pickup_location", pickupLocation);
      if (imageFile) form.append("image", imageFile);
      return createResource(form);
    },
    onSuccess: () => {
      setShowCreate(false);
      setTitle("");
      setDescription("");
      setPickupLocation("");
      setImageFile(null);
      setFeedback({ type: "success", text: "Resource listing published." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Failed to create listing.") }),
  });

  const requestMutation = useMutation({
    mutationFn: () =>
      requestResource(requestTarget!.id, requestMsg, returnDate || undefined),
    onSuccess: () => {
      setRequestTarget(null);
      setRequestMsg("");
      setReturnDate("");
      setFeedback({ type: "success", text: "Resource request submitted to the owner." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Request failed.") }),
  });

  const reportMutation = useMutation({
    mutationFn: () => reportResourceListing(reportTarget!.id, reportReason),
    onSuccess: () => {
      setReportTarget(null);
      setReportReason("");
      setFeedback({ type: "success", text: "Report submitted for administrator review." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Report failed.") }),
  });

  const decideMutation = useMutation({
    mutationFn: ({ id, action }: { id: number; action: "APPROVE" | "REJECT" }) =>
      decideResourceRequest(id, action),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Request updated." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Action failed.") }),
  });

  const returnMutation = useMutation({
    mutationFn: (id: number) => markResourceReturned(id),
    onSuccess: (updated) => {
      setFeedback({
        type: "success",
        text:
          updated.listing_status === "REMOVED"
            ? "Item marked as returned."
            : "Item marked as returned and available again.",
      });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to mark item as returned."),
      }),
  });

  const completeMutation = useMutation({
    mutationFn: (id: number) => completeResourceRequest(id),
    onSuccess: (result) => {
      if (!result.completed) {
        setFeedback({
          type: "success",
          text:
            result.reputation?.explanation ||
            "Confirmation recorded. Waiting for the other participant to confirm.",
        });
      } else {
        setFeedback({
          type: "success",
          text:
            result.request.listing_preference === "GIVE_AWAY"
              ? "Receipt confirmed and transaction completed."
              : "Exchange confirmed and transaction completed.",
        });
      }
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Failed to confirm completion."),
      }),
  });

  const handleCreateSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    createMutation.mutate();
  };

  return (
    <AppLayout title="Resource Exchange">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Package className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Lend, borrow, or exchange books, electronics, lab gear, and study materials.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" />
            Share Resource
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

        {/* Navigation Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          {(
            [
              ["browse", "Browse Resources"],
              ["mine", "My Listings"],
              ["incoming", "Incoming Requests"],
              ["outgoing", "My Requests"],
              ...(isAdmin ? [["moderation", "Moderation"]] : []),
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
                  placeholder="Search books, calculators, lab kits..."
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
                {Object.entries(CATEGORY_LABELS).map(([val, label]) => (
                  <option key={val} value={val}>
                    {label}
                  </option>
                ))}
              </select>
              <select
                value={prefFilter}
                onChange={(e) => setPrefFilter(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Preferences</option>
                <option value="LEND">Lend</option>
                <option value="EXCHANGE">Exchange</option>
                <option value="GIVE_AWAY">Give Away</option>
              </select>
            </div>

            {loadingBrowse ? (
              <p className="text-sm text-slate-500 py-8 text-center">Loading listings...</p>
            ) : listings.length === 0 ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
                No matching resources found. Click &ldquo;Share Resource&rdquo; to post one!
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {listings.map((item) => (
                  <article
                    key={item.id}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm flex flex-col"
                  >
                    {item.image_url && (
                      <AuthImage
                        apiPath={item.image_url}
                        alt={item.title}
                        className="w-full h-40 object-cover border-b border-slate-200 dark:border-slate-800"
                      />
                    )}
                    <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                      <div>
                        <div className="flex items-center justify-between gap-2 text-[11px] font-semibold">
                          <span className="text-indigo-600 dark:text-indigo-400">
                            {CATEGORY_LABELS[item.category]}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 ${STATUS_BADGE[item.status] || ""}`}
                          >
                            {item.status}
                          </span>
                        </div>
                        <h3 className="mt-1.5 font-semibold text-base">{item.title}</h3>
                        <p className="mt-1 text-xs text-slate-600 dark:text-slate-400 line-clamp-3">
                          {item.description}
                        </p>
                      </div>

                      <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2 text-xs">
                        <div className="flex justify-between text-slate-500">
                          <span>
                            {item.owner_name}
                            {item.owner_department ? ` (${item.owner_department})` : ""}
                          </span>
                          <span>
                            {item.preference} • {item.condition}
                          </span>
                        </div>
                        {item.pickup_location && (
                          <p className="text-[11px] text-slate-500">
                            Pickup: {item.pickup_location}
                          </p>
                        )}
                        <div className="flex items-center justify-between gap-2 pt-1">
                          {item.owner_id !== user?.id && item.status === "AVAILABLE" ? (
                            <button
                              type="button"
                              onClick={() => setRequestTarget(item)}
                              className="flex-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700"
                            >
                              Request Item
                            </button>
                          ) : (
                            <span className="text-[11px] text-slate-400">
                              {item.owner_id === user?.id ? "Your listing" : item.status}
                            </span>
                          )}
                          {item.owner_id !== user?.id && (
                            <button
                              type="button"
                              onClick={() => setReportTarget(item)}
                              title="Report inappropriate listing"
                              className="rounded-lg border border-slate-200 dark:border-slate-700 p-1.5 text-slate-500 hover:text-rose-600"
                            >
                              <Flag className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {/* MY LISTINGS TAB */}
        {tab === "mine" && (
          <div className="space-y-3">
            {myListings.length === 0 ? (
              <p className="text-sm text-slate-500">You have not created any listings yet.</p>
            ) : (
              myListings.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-sm">{item.title}</h3>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          STATUS_BADGE[item.status] || ""
                        }`}
                      >
                        {item.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {CATEGORY_LABELS[item.category]} • {item.preference}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    {(item.status === "AVAILABLE" || item.status === "UNAVAILABLE") && (
                      <button
                        type="button"
                        onClick={() =>
                          updateResource(item.id, {
                            status: item.status === "AVAILABLE" ? "UNAVAILABLE" : "AVAILABLE",
                          }).then(invalidateAll)
                        }
                        className="rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-1.5 font-medium"
                      >
                        {item.status === "AVAILABLE" ? "Mark Unavailable" : "Mark Available"}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => deleteResource(item.id).then(invalidateAll)}
                      className="rounded-lg border border-rose-200 dark:border-rose-900 px-2.5 py-1.5 text-rose-600 dark:text-rose-400"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* INCOMING REQUESTS TAB */}
        {tab === "incoming" && (
          <div className="space-y-3">
            {incomingReqs.length === 0 ? (
              <p className="text-sm text-slate-500">No incoming requests for your listings.</p>
            ) : (
              incomingReqs.map((r) => (
                <div
                  key={r.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-sm">{r.listing_title}</span>
                      {r.listing_preference && (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                          {PREFERENCE_LABELS[r.listing_preference]}
                        </span>
                      )}
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          STATUS_BADGE[r.status] || ""
                        }`}
                      >
                        {r.status}
                      </span>
                      {r.listing_status === "REMOVED" && (
                        <span className="rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700 dark:bg-rose-950 dark:text-rose-300">
                          Listing removed
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-400">
                      From <strong>{r.requester_name}</strong>: &ldquo;{r.message}&rdquo;
                    </p>
                    {r.requester_email && (
                      <p className="text-xs text-emerald-600 dark:text-emerald-400">
                        Approved contact: {r.requester_email}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    {r.status === "PENDING" && (
                      <>
                        {r.listing_status !== "REMOVED" && (
                          <button
                            type="button"
                            onClick={() => decideMutation.mutate({ id: r.id, action: "APPROVE" })}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-medium text-white"
                          >
                            <Check className="w-3.5 h-3.5" /> Approve
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => decideMutation.mutate({ id: r.id, action: "REJECT" })}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-300 px-3 py-1.5 font-medium text-rose-600"
                        >
                          <X className="w-3.5 h-3.5" /> Reject
                        </button>
                      </>
                    )}
                    {r.status === "APPROVED" && r.listing_preference === "LEND" && (
                      <button
                        type="button"
                        disabled={returnMutation.isPending}
                        onClick={() => returnMutation.mutate(r.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white disabled:opacity-60"
                      >
                        <RotateCcw className="w-3.5 h-3.5" /> Mark Returned
                      </button>
                    )}
                    {r.status === "APPROVED" &&
                      r.listing_preference === "EXCHANGE" &&
                      (r.owner_confirmed_at ? (
                        <span className="text-slate-500 dark:text-slate-400">
                          Confirmed by you • Waiting for requester
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={completeMutation.isPending}
                          onClick={() => completeMutation.mutate(r.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white disabled:opacity-60"
                        >
                          <Check className="w-3.5 h-3.5" /> Confirm Exchange
                        </button>
                      ))}
                    {r.status === "APPROVED" && r.listing_preference === "GIVE_AWAY" && (
                      <span className="text-slate-500 dark:text-slate-400">
                        Awaiting recipient confirmation
                      </span>
                    )}
                    {r.status === "APPROVED" && !r.listing_preference && (
                      <span className="text-slate-500 dark:text-slate-400">
                        Preference unavailable
                      </span>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* OUTGOING REQUESTS TAB */}
        {tab === "outgoing" && (
          <div className="space-y-3">
            {myReqs.length === 0 ? (
              <p className="text-sm text-slate-500">You have not requested any resources yet.</p>
            ) : (
              myReqs.map((r) => (
                <div
                  key={r.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-sm">{r.listing_title}</span>
                      {r.listing_preference && (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                          {PREFERENCE_LABELS[r.listing_preference]}
                        </span>
                      )}
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          STATUS_BADGE[r.status] || ""
                        }`}
                      >
                        {r.status}
                      </span>
                      {r.listing_status === "REMOVED" && (
                        <span className="rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700 dark:bg-rose-950 dark:text-rose-300">
                          Listing removed
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500">&ldquo;{r.message}&rdquo;</p>
                    {r.owner_email && (
                      <p className="text-xs text-emerald-600 dark:text-emerald-400">
                        Owner contact: {r.owner_email}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    {r.status === "PENDING" && (
                      <button
                        type="button"
                        onClick={() => cancelResourceRequest(r.id).then(invalidateAll)}
                        className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium"
                      >
                        Cancel Request
                      </button>
                    )}
                    {r.status === "APPROVED" && r.listing_preference === "LEND" && (
                      <span className="text-slate-500 dark:text-slate-400">
                        Awaiting owner return confirmation
                      </span>
                    )}
                    {r.status === "APPROVED" &&
                      r.listing_preference === "EXCHANGE" &&
                      (r.requester_confirmed_at ? (
                        <span className="text-slate-500 dark:text-slate-400">
                          Confirmed by you • Waiting for owner
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={completeMutation.isPending}
                          onClick={() => completeMutation.mutate(r.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white disabled:opacity-60"
                        >
                          <Check className="w-3.5 h-3.5" /> Confirm Exchange
                        </button>
                      ))}
                    {r.status === "APPROVED" && r.listing_preference === "GIVE_AWAY" && (
                      <button
                        type="button"
                        disabled={completeMutation.isPending}
                        onClick={() => completeMutation.mutate(r.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white disabled:opacity-60"
                      >
                        <Check className="w-3.5 h-3.5" /> Confirm Receipt
                      </button>
                    )}
                    {r.status === "APPROVED" && !r.listing_preference && (
                      <span className="text-slate-500 dark:text-slate-400">
                        Preference unavailable
                      </span>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* ADMIN MODERATION TAB */}
        {tab === "moderation" && isAdmin && (
          <div className="space-y-3">
            {reports.length === 0 ? (
              <p className="text-sm text-slate-500">No resource reports submitted.</p>
            ) : (
              reports.map((rep) => (
                <div
                  key={rep.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <ShieldAlert className="w-4 h-4 text-rose-500" />
                      <span className="font-semibold text-sm">{rep.listing_title}</span>
                      <span className="text-xs text-slate-500">({rep.status})</span>
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-400">
                      Reported by {rep.reporter_name || "User"}: {rep.reason}
                    </p>
                  </div>
                  {rep.status === "OPEN" && (
                    <div className="flex gap-2 text-xs">
                      <button
                        type="button"
                        onClick={() =>
                          resolveResourceReport(rep.id, {
                            status: "RESOLVED",
                            remove_listing: true,
                            resolution_note: "Listing removed by administrator.",
                          }).then(invalidateAll)
                        }
                        className="rounded-lg bg-rose-600 px-3 py-1.5 font-medium text-white"
                      >
                        Remove Listing
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          resolveResourceReport(rep.id, {
                            status: "DISMISSED",
                            remove_listing: false,
                          }).then(invalidateAll)
                        }
                        className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {/* CREATE LISTING MODAL */}
        {showCreate && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={handleCreateSubmit}
              className="w-full max-w-lg rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Share a Campus Resource</h2>
                <button type="button" onClick={() => setShowCreate(false)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>

              <input
                type="text"
                required
                placeholder="Resource Title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <textarea
                required
                rows={3}
                placeholder="Description (edition, included accessories, lending rules...)"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div className="grid gap-3 sm:grid-cols-3">
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as ResourceCategory)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                >
                  {Object.entries(CATEGORY_LABELS).map(([val, label]) => (
                    <option key={val} value={val}>
                      {label}
                    </option>
                  ))}
                </select>
                <select
                  value={condition}
                  onChange={(e) => setCondition(e.target.value as ResourceCondition)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                >
                  <option value="NEW">New</option>
                  <option value="LIKE_NEW">Like New</option>
                  <option value="GOOD">Good</option>
                  <option value="FAIR">Fair</option>
                </select>
                <select
                  value={preference}
                  onChange={(e) => setPreference(e.target.value as ExchangePreference)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                >
                  <option value="LEND">Lend</option>
                  <option value="EXCHANGE">Exchange</option>
                  <option value="GIVE_AWAY">Give Away</option>
                </select>
              </div>
              <input
                type="text"
                placeholder="Preferred Pickup Location (optional)"
                value={pickupLocation}
                onChange={(e) => setPickupLocation(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">
                  Photo (PNG/JPG/WEBP, max 3 MB)
                </label>
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.webp"
                  onChange={(e) => setImageFile(e.target.files?.[0] || null)}
                  className="text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {createMutation.isPending ? "Publishing..." : "Publish Resource"}
              </button>
            </form>
          </div>
        )}

        {/* REQUEST MODAL */}
        {requestTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                requestMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Request: {requestTarget.title}</h2>
                <button type="button" onClick={() => setRequestTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <textarea
                required
                rows={3}
                placeholder="Write a brief note to the owner (purpose, pickup timing...)"
                value={requestMsg}
                onChange={(e) => setRequestMsg(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div>
                <label className="block text-xs text-slate-500 mb-1">
                  Proposed Return Date (optional)
                </label>
                <input
                  type="date"
                  value={returnDate}
                  onChange={(e) => setReturnDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={requestMutation.isPending}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Submit Request
              </button>
            </form>
          </div>
        )}

        {/* REPORT MODAL */}
        {reportTarget && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                reportMutation.mutate();
              }}
              className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Report Listing</h2>
                <button type="button" onClick={() => setReportTarget(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <textarea
                required
                rows={3}
                placeholder="Describe why this listing is inappropriate or misleading..."
                value={reportReason}
                onChange={(e) => setReportReason(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={reportMutation.isPending}
                className="w-full rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700"
              >
                Submit Report
              </button>
            </form>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
