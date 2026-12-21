import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  Calendar,
  Check,
  ExternalLink,
  FileDown,
  Megaphone,
  Pin,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { AuthImage } from "../components/AuthImage";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  createBulletin,
  deleteBulletin,
  listArchivedBulletins,
  listBulletins,
  listMyBulletins,
  markBulletinRead,
  openAuthenticatedAttachment,
  updateBulletin,
} from "../services/bulletinService";
import {
  EVENT_CATEGORIES,
  NOTICE_CATEGORIES,
  type BulletinType,
  type NoticePriority,
} from "../types/bulletin";

type FilterTab = "ALL" | "NOTICE" | "EVENT" | "MINE" | "ARCHIVE";

const PRIORITY_STYLE: Record<NoticePriority, string> = {
  NORMAL: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  IMPORTANT: "bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  URGENT: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
};

export function CampusBulletinPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMINISTRATOR";
  const canPublish = user?.role === "FACULTY" || user?.role === "ADMINISTRATOR";

  const [tab, setTab] = useState<FilterTab>("ALL");
  const [searchQ, setSearchQ] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Create modal state
  const [showCreate, setShowCreate] = useState(false);
  const [contentType, setContentType] = useState<BulletinType>("NOTICE");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("ACADEMIC");
  const [expiresAt, setExpiresAt] = useState(
    new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 16)
  );
  // Notice fields
  const [priority, setPriority] = useState<NoticePriority>("NORMAL");
  const [targetAudience, setTargetAudience] = useState("ALL");
  const [isPinned, setIsPinned] = useState(false);
  // Event fields
  const [organizer, setOrganizer] = useState("");
  const [venue, setVenue] = useState("");
  const [startAt, setStartAt] = useState(
    new Date(Date.now() + 2 * 86400000).toISOString().slice(0, 16)
  );
  const [endAt, setEndAt] = useState(
    new Date(Date.now() + 2 * 86400000 + 7200000).toISOString().slice(0, 16)
  );
  const [registrationUrl, setRegistrationUrl] = useState("");
  const [registrationDeadline, setRegistrationDeadline] = useState("");
  const [fileUpload, setFileUpload] = useState<File | null>(null);

  const isFeedTab = tab === "ALL" || tab === "NOTICE" || tab === "EVENT";

  const { data: bulletins = [], isLoading } = useQuery({
    queryKey: ["bulletins", tab, searchQ, categoryFilter],
    queryFn: () => {
      if (tab === "MINE") return listMyBulletins();
      if (tab === "ARCHIVE") return listArchivedBulletins({ q: searchQ });
      return listBulletins({
        content_type: tab === "ALL" ? "" : tab,
        q: searchQ,
        category: categoryFilter,
      });
    },
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["bulletins"] });
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const createMutation = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("content_type", contentType);
      form.append("title", title);
      form.append("description", description);
      form.append("category", category);
      form.append("expires_at", new Date(expiresAt).toISOString());
      if (contentType === "NOTICE") {
        form.append("priority", priority);
        form.append("target_audience", targetAudience);
        if (isAdmin && isPinned) form.append("is_pinned", "true");
      } else {
        form.append("organizer", organizer);
        form.append("venue", venue);
        form.append("start_at", new Date(startAt).toISOString());
        form.append("end_at", new Date(endAt).toISOString());
        if (registrationUrl) form.append("registration_url", registrationUrl);
        if (registrationDeadline) {
          form.append("registration_deadline", new Date(registrationDeadline).toISOString());
        }
      }
      if (fileUpload) form.append("file", fileUpload);
      return createBulletin(form);
    },
    onSuccess: () => {
      setShowCreate(false);
      setTitle("");
      setDescription("");
      setOrganizer("");
      setVenue("");
      setRegistrationUrl("");
      setRegistrationDeadline("");
      setFileUpload(null);
      setFeedback({ type: "success", text: `${contentType} published to Campus Bulletin.` });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Publish failed.") }),
  });

  const handlePublish = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    createMutation.mutate();
  };

  const availableCategories =
    tab === "NOTICE"
      ? NOTICE_CATEGORIES
      : tab === "EVENT"
      ? EVENT_CATEGORIES
      : [...new Set([...NOTICE_CATEGORIES, ...EVENT_CATEGORIES])];

  return (
    <AppLayout title="Campus Bulletin">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Unified campus notices, circulars, and college-wide events.
          </p>
          {canPublish && (
            <button
              type="button"
              onClick={() => setShowCreate(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Plus className="w-4 h-4" />
              Publish Notice / Event
            </button>
          )}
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

        {/* Unified Module Filter Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          {(
            [
              ["ALL", "All"],
              ["NOTICE", "Notices"],
              ["EVENT", "Events"],
              ...(canPublish ? [["MINE", "My Posts"]] : []),
              ...(isAdmin ? [["ARCHIVE", "Archive (Admin)"]] : []),
            ] as [FilterTab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => {
                setTab(key);
                setCategoryFilter("");
              }}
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

        {(isFeedTab || tab === "ARCHIVE") && (
          <div className="flex flex-wrap gap-3">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search notices and events..."
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
              />
            </div>
            {isFeedTab && (
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Categories</option>
                {availableCategories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            )}
          </div>
        )}

        {isLoading ? (
          <p className="text-sm text-slate-500 py-8 text-center">Loading Campus Bulletin...</p>
        ) : bulletins.length === 0 ? (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            No bulletin posts found in this view.
          </div>
        ) : (
          <div className="space-y-4">
            {bulletins.map((item) => {
              const isUrgent = item.notice?.priority === "URGENT";
              const isImportant = item.notice?.priority === "IMPORTANT";
              return (
                <article
                  key={item.id}
                  className={`rounded-xl border bg-white dark:bg-slate-900 p-5 shadow-sm space-y-3 ${
                    isUrgent
                      ? "border-rose-300 dark:border-rose-800"
                      : isImportant || item.notice?.is_pinned
                      ? "border-amber-300 dark:border-amber-800"
                      : "border-slate-200 dark:border-slate-800"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold ${
                          item.content_type === "NOTICE"
                            ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                            : "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                        }`}
                      >
                        {item.content_type === "NOTICE" ? (
                          <Megaphone className="w-3 h-3" />
                        ) : (
                          <Calendar className="w-3 h-3" />
                        )}
                        {item.content_type}
                      </span>
                      <span className="font-semibold text-slate-600 dark:text-slate-300">
                        {item.category}
                      </span>
                      {item.notice && (
                        <span
                          className={`rounded-full px-2 py-0.5 font-semibold ${
                            PRIORITY_STYLE[item.notice.priority]
                          }`}
                        >
                          {item.notice.priority}
                        </span>
                      )}
                      {item.notice?.is_pinned && (
                        <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400 font-semibold">
                          <Pin className="w-3 h-3" /> Pinned
                        </span>
                      )}
                      {!item.is_read && item.status === "PUBLISHED" && (
                        <span className="rounded-full bg-blue-600 px-2 py-0.5 text-[10px] font-bold text-white">
                          UNREAD
                        </span>
                      )}
                      {item.status !== "PUBLISHED" && (
                        <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 font-semibold">
                          {item.status}
                        </span>
                      )}
                    </div>

                    <span className="text-slate-500">
                      Expires: {new Date(item.expires_at).toLocaleString()}
                    </span>
                  </div>

                  <div className="flex flex-col md:flex-row gap-4">
                    {item.event?.poster_url && (
                      <AuthImage
                        apiPath={item.event.poster_url}
                        alt={item.title}
                        className="w-full md:w-48 h-36 object-cover rounded-lg border border-slate-200 dark:border-slate-800"
                      />
                    )}
                    <div className="flex-1 space-y-2">
                      <h2 className="text-base font-bold">{item.title}</h2>
                      <p className="text-sm text-slate-600 dark:text-slate-300 whitespace-pre-line">
                        {item.description}
                      </p>

                      {item.event && (
                        <div className="rounded-lg bg-slate-50 dark:bg-slate-950 p-3 text-xs space-y-1">
                          <p>
                            <strong>Organizer:</strong> {item.event.organizer} •{" "}
                            <strong>Venue:</strong> {item.event.venue}
                          </p>
                          <p>
                            <strong>Starts:</strong>{" "}
                            {new Date(item.event.start_at).toLocaleString()} —{" "}
                            <strong>Ends:</strong> {new Date(item.event.end_at).toLocaleString()}
                          </p>
                          {item.event.registration_deadline && (
                            <p className="text-amber-700 dark:text-amber-400">
                              External Google Form deadline:{" "}
                              {new Date(item.event.registration_deadline).toLocaleString()}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
                    <span className="text-slate-500">
                      Posted by {item.author_name || "Staff"}
                      {item.department ? ` (${item.department.code})` : ""}
                    </span>

                    <div className="flex flex-wrap items-center gap-2">
                      {item.event?.registration_url && item.status === "PUBLISHED" && (
                        <a
                          href={item.event.registration_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-700"
                        >
                          Register (Google Forms)
                          <ExternalLink className="w-3.5 h-3.5" />
                        </a>
                      )}
                      {item.notice?.attachment_url && (
                        <button
                          type="button"
                          onClick={() =>
                            openAuthenticatedAttachment(
                              item.notice!.attachment_url!,
                              `notice_${item.id}`
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium"
                        >
                          <FileDown className="w-3.5 h-3.5" /> Attachment
                        </button>
                      )}
                      {!item.is_read && item.status === "PUBLISHED" && (
                        <button
                          type="button"
                          onClick={() => markBulletinRead(item.id).then(invalidateAll)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-2.5 py-1.5 font-medium"
                        >
                          <Check className="w-3.5 h-3.5" /> Mark Read
                        </button>
                      )}
                      {isAdmin && item.content_type === "NOTICE" && (
                        <button
                          type="button"
                          onClick={() =>
                            updateBulletin(item.id, {
                              is_pinned: !item.notice?.is_pinned,
                            }).then(invalidateAll)
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-amber-300 px-2.5 py-1.5 font-medium text-amber-700 dark:text-amber-300"
                        >
                          <Pin className="w-3.5 h-3.5" />{" "}
                          {item.notice?.is_pinned ? "Unpin" : "Pin"}
                        </button>
                      )}
                      {isAdmin && item.status !== "ARCHIVED" && (
                        <button
                          type="button"
                          onClick={() =>
                            updateBulletin(item.id, { status: "ARCHIVED" }).then(invalidateAll)
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-2.5 py-1.5 font-medium"
                        >
                          <Archive className="w-3.5 h-3.5" /> Archive
                        </button>
                      )}
                      {(isAdmin || item.author_id === user?.id) && (
                        <button
                          type="button"
                          onClick={() => deleteBulletin(item.id).then(invalidateAll)}
                          className="rounded-lg border border-rose-200 dark:border-rose-900 p-1.5 text-rose-600"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* PUBLISH NOTICE / EVENT MODAL */}
        {showCreate && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <form
              onSubmit={handlePublish}
              className="w-full max-w-lg rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Publish to Campus Bulletin</h2>
                <button type="button" onClick={() => setShowCreate(false)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2">
                {(["NOTICE", "EVENT"] as BulletinType[]).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => {
                      setContentType(t);
                      setCategory(t === "NOTICE" ? "ACADEMIC" : "WORKSHOP");
                    }}
                    className={`rounded-lg py-2 text-xs font-semibold border ${
                      contentType === t
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "border-slate-300 dark:border-slate-700"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>

              <input
                type="text"
                required
                placeholder="Title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <textarea
                required
                rows={3}
                placeholder="Description / circular details..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />

              <div className="grid gap-3 sm:grid-cols-2">
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                >
                  {(contentType === "NOTICE" ? NOTICE_CATEGORIES : EVENT_CATEGORIES).map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
                <div>
                  <label className="block text-[11px] text-slate-500 mb-0.5">
                    Auto-Expiry Date &amp; Time
                  </label>
                  <input
                    type="datetime-local"
                    required
                    value={expiresAt}
                    onChange={(e) => setExpiresAt(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>

              {contentType === "NOTICE" ? (
                <div className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <select
                      value={priority}
                      onChange={(e) => setPriority(e.target.value as NoticePriority)}
                      className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                    >
                      <option value="NORMAL">Priority: NORMAL</option>
                      <option value="IMPORTANT">Priority: IMPORTANT</option>
                      <option value="URGENT">Priority: URGENT</option>
                    </select>
                    <select
                      value={targetAudience}
                      onChange={(e) => setTargetAudience(e.target.value)}
                      className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                    >
                      <option value="ALL">Audience: Entire College</option>
                      <option value="STUDENTS">Audience: Students</option>
                      <option value="FACULTY">Audience: Faculty</option>
                      <option value="DEPARTMENT">Audience: My Department</option>
                    </select>
                  </div>
                  {isAdmin && (
                    <label className="flex items-center gap-2 text-xs">
                      <input
                        type="checkbox"
                        checked={isPinned}
                        onChange={(e) => setIsPinned(e.target.checked)}
                      />
                      Pin this notice to top of Campus Bulletin
                    </label>
                  )}
                  <div>
                    <label className="block text-xs text-slate-500 mb-1">
                      Circular Attachment (PDF / Image, max 5 MB)
                    </label>
                    <input
                      type="file"
                      accept=".pdf,.png,.jpg,.jpeg,.webp"
                      onChange={(e) => setFileUpload(e.target.files?.[0] || null)}
                      className="text-xs"
                    />
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <input
                      type="text"
                      required
                      placeholder="Organizer (e.g. CSE Club)"
                      value={organizer}
                      onChange={(e) => setOrganizer(e.target.value)}
                      className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                    />
                    <input
                      type="text"
                      required
                      placeholder="Venue (e.g. Main Auditorium)"
                      value={venue}
                      onChange={(e) => setVenue(e.target.value)}
                      className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                    />
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="block text-[11px] text-slate-500 mb-0.5">Start</label>
                      <input
                        type="datetime-local"
                        required
                        value={startAt}
                        onChange={(e) => setStartAt(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-slate-500 mb-0.5">End</label>
                      <input
                        type="datetime-local"
                        required
                        value={endAt}
                        onChange={(e) => setEndAt(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
                      />
                    </div>
                  </div>
                  <input
                    type="url"
                    placeholder="Google Forms Registration URL (https://forms.gle/...)"
                    value={registrationUrl}
                    onChange={(e) => setRegistrationUrl(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                  <div>
                    <label className="block text-[11px] text-slate-500 mb-0.5">
                      Google Forms Registration Deadline (optional)
                    </label>
                    <input
                      type="datetime-local"
                      value={registrationDeadline}
                      onChange={(e) => setRegistrationDeadline(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-500 mb-1">
                      Event Poster Image (PNG/JPG/WEBP)
                    </label>
                    <input
                      type="file"
                      accept=".png,.jpg,.jpeg,.webp"
                      onChange={(e) => setFileUpload(e.target.files?.[0] || null)}
                      className="text-xs"
                    />
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={createMutation.isPending}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                {createMutation.isPending ? "Publishing..." : `Publish ${contentType}`}
              </button>
            </form>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
