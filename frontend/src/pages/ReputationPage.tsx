import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Award,
  BookOpenCheck,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  HandHelping,
  History,
  Info,
  Lock,
  RotateCcw,
  SearchCheck,
  Sparkles,
  TrendingUp,
  Trophy,
  Users,
  XCircle,
} from "lucide-react";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  fetchMyBadgeHistory,
  fetchMyBadges,
  fetchMyContributions,
  fetchMyReputationSummary,
  fetchReputationRules,
} from "../services/reputationService";
import {
  CORE_MODULE_ORDER,
  MODULE_LABELS,
  SOURCE_TYPE_LABELS,
  type BadgeHistoryAction,
  type ContributionModule,
  type ContributionStatus,
} from "../types/reputation";

type TabKey = "overview" | "contributions" | "badge-history" | "rules";

function renderBadgeIcon(iconKey: string, className = "w-5 h-5") {
  switch (iconKey) {
    case "sparkles":
      return <Sparkles className={className} />;
    case "trending-up":
      return <TrendingUp className={className} />;
    case "users":
      return <Users className={className} />;
    case "trophy":
      return <Trophy className={className} />;
    case "hand-helping":
      return <HandHelping className={className} />;
    case "check-circle":
      return <CheckCircle2 className={className} />;
    case "search-check":
      return <SearchCheck className={className} />;
    case "book-open-check":
      return <BookOpenCheck className={className} />;
    default:
      return <Award className={className} />;
  }
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

const ACTION_BADGE_CLASSES: Record<BadgeHistoryAction, string> = {
  EARNED:
    "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-900",
  REINSTATED:
    "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-900",
  REVOKED:
    "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-900",
};

const CONTRIB_STATUS_CLASSES: Record<ContributionStatus, string> = {
  AWARDED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300",
  REVOKED: "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300",
};

export function ReputationPage() {
  const [tab, setTab] = useState<TabKey>("overview");
  const [moduleFilter, setModuleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [contribPage, setContribPage] = useState(1);

  const [actionFilter, setActionFilter] = useState("");
  const [historyPage, setHistoryPage] = useState(1);

  const summaryQuery = useQuery({
    queryKey: ["reputation", "me", "summary"],
    queryFn: fetchMyReputationSummary,
  });

  const badgesQuery = useQuery({
    queryKey: ["reputation", "me", "badges"],
    queryFn: fetchMyBadges,
    enabled: Boolean(summaryQuery.data?.eligible),
  });

  const contributionsQuery = useQuery({
    queryKey: ["reputation", "me", "contributions", moduleFilter, statusFilter, contribPage],
    queryFn: () =>
      fetchMyContributions({
        module: moduleFilter,
        status: statusFilter,
        page: contribPage,
        per_page: 10,
      }),
    enabled: tab === "contributions" && Boolean(summaryQuery.data?.eligible),
  });

  const badgeHistoryQuery = useQuery({
    queryKey: ["reputation", "me", "badge-history", actionFilter, historyPage],
    queryFn: () =>
      fetchMyBadgeHistory({
        action: actionFilter,
        page: historyPage,
        per_page: 10,
      }),
    enabled: tab === "badge-history" && Boolean(summaryQuery.data?.eligible),
  });

  const rulesQuery = useQuery({
    queryKey: ["reputation", "rules"],
    queryFn: fetchReputationRules,
    enabled: tab === "rules" || summaryQuery.data?.eligible === false,
  });

  const summary = summaryQuery.data;
  const isEligible = summary?.eligible === true;

  const milestonePercent = (() => {
    if (!summary || !summary.next_milestone) return 100;
    const { threshold, remaining_points } = summary.next_milestone;
    if (threshold <= 0) return 100;
    const earned = Math.max(0, threshold - remaining_points);
    return Math.min(100, Math.round((earned / threshold) * 100));
  })();

  const activeTab: TabKey = !isEligible && summaryQuery.isSuccess ? "rules" : tab;

  return (
    <AppLayout title="Reputation & Contributions">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <Award className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
              Reputation &amp; Contributions
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-0.5">
              Track your own verified campus contributions, points, and earned badges.
            </p>
          </div>
        </div>

        {/* Loading state */}
        {summaryQuery.isLoading && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
            Loading your reputation profile...
          </div>
        )}

        {/* Error state */}
        {summaryQuery.isError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 p-4 flex flex-wrap items-center justify-between gap-3 text-sm text-rose-700 dark:text-rose-300"
          >
            <span>
              {extractApiErrorMessage(summaryQuery.error, "Unable to load reputation summary.")}
            </span>
            <button
              type="button"
              onClick={() => summaryQuery.refetch()}
              className="rounded-lg border border-rose-300 dark:border-rose-800 px-3 py-1.5 text-xs font-medium hover:bg-rose-100 dark:hover:bg-rose-900/50"
            >
              Retry
            </button>
          </div>
        )}

        {/* Non-student informational banner */}
        {summaryQuery.isSuccess && !isEligible && (
          <div className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/70 dark:bg-indigo-950/30 p-4 flex items-start gap-3">
            <Info className="w-5 h-5 text-indigo-600 dark:text-indigo-400 shrink-0 mt-0.5" />
            <div className="text-sm text-slate-700 dark:text-slate-200">
              <p className="font-semibold">Student-Only Reputation Program</p>
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                Only active student accounts earn reputation points and badges. You can review the
                current contribution rules and badge criteria below.
              </p>
            </div>
          </div>
        )}

        {/* Tabs */}
        {summaryQuery.isSuccess && (
          <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
            {isEligible && (
              <>
                <button
                  type="button"
                  onClick={() => setTab("overview")}
                  className={`rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    activeTab === "overview"
                      ? "bg-indigo-600 text-white"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  Overview &amp; Badges
                </button>
                <button
                  type="button"
                  onClick={() => setTab("contributions")}
                  className={`rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    activeTab === "contributions"
                      ? "bg-indigo-600 text-white"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  Contribution History
                </button>
                <button
                  type="button"
                  onClick={() => setTab("badge-history")}
                  className={`rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    activeTab === "badge-history"
                      ? "bg-indigo-600 text-white"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  Badge History
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setTab("rules")}
              className={`rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                activeTab === "rules"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              How Points Work
            </button>
          </div>
        )}

        {/* OVERVIEW & BADGES TAB */}
        {summaryQuery.isSuccess && isEligible && activeTab === "overview" && summary && (
          <div className="space-y-6">
            {/* Summary Card + Next Milestone */}
            <div className="grid gap-4 lg:grid-cols-3">
              <section className="rounded-2xl border border-indigo-200 dark:border-indigo-900 bg-gradient-to-br from-indigo-50 via-white to-violet-50 dark:from-indigo-950/60 dark:via-slate-900 dark:to-slate-900 p-5 shadow-sm lg:col-span-2">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                      Your Contribution Points
                    </p>
                    <p className="text-4xl font-bold mt-1 tracking-tight">
                      {summary.total_points}
                    </p>
                    <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                      {summary.active_badge_count} active badge
                      {summary.active_badge_count === 1 ? "" : "s"} earned
                    </p>
                  </div>

                  <div className="space-y-1.5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Qualifying Modules ({summary.qualifying_modules.length}/3)
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {CORE_MODULE_ORDER.map((mod) => {
                        const active = summary.qualifying_modules.includes(mod);
                        return (
                          <span
                            key={mod}
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium border ${
                              active
                                ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-900"
                                : "bg-white text-slate-500 border-slate-200 dark:bg-slate-900 dark:text-slate-400 dark:border-slate-700"
                            }`}
                          >
                            {active ? (
                              <CheckCircle2 className="w-3 h-3" />
                            ) : (
                              <Clock className="w-3 h-3" />
                            )}
                            {MODULE_LABELS[mod]}
                          </span>
                        );
                      })}
                    </div>
                  </div>
                </div>

                {/* Next Milestone Progress */}
                <div className="mt-5 pt-4 border-t border-indigo-100 dark:border-indigo-900/60">
                  {summary.next_milestone ? (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-slate-700 dark:text-slate-200">
                          Next Milestone: {summary.next_milestone.name} (
                          {summary.next_milestone.threshold} pts)
                        </span>
                        <span className="text-indigo-700 dark:text-indigo-300 font-medium">
                          {summary.next_milestone.remaining_points} pts to go
                        </span>
                      </div>
                      <div className="mt-2 h-2.5 w-full rounded-full bg-indigo-100 dark:bg-slate-800 overflow-hidden">
                        <div
                          className="h-full rounded-full bg-indigo-600 dark:bg-indigo-400 transition-all"
                          style={{ width: `${milestonePercent}%` }}
                          role="progressbar"
                          aria-valuenow={milestonePercent}
                          aria-valuemin={0}
                          aria-valuemax={100}
                          aria-label="Next milestone progress"
                        />
                      </div>
                    </>
                  ) : (
                    <div className="flex items-center gap-2 text-xs font-medium text-emerald-700 dark:text-emerald-300">
                      <Trophy className="w-4 h-4" />
                      All currently configured point milestones reached!
                    </div>
                  )}
                </div>
              </section>

              {/* Module-Wise Points Breakdown */}
              <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
                <h3 className="text-sm font-semibold">Module Points Breakdown</h3>
                <ul className="mt-3 space-y-2.5">
                  {(Object.keys(MODULE_LABELS) as ContributionModule[]).map((mod) => {
                    const pts = summary.module_breakdown[mod] ?? 0;
                    const pct =
                      summary.total_points > 0
                        ? Math.round((pts / summary.total_points) * 100)
                        : 0;
                    return (
                      <li key={mod} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-slate-600 dark:text-slate-300">
                            {MODULE_LABELS[mod]}
                          </span>
                          <span className="font-semibold">{pts} pts</span>
                        </div>
                        <div className="h-1.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-indigo-500 dark:bg-indigo-400"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </section>
            </div>

            {/* Badge Gallery */}
            <section className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-semibold">Badge Gallery</h3>
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 px-2.5 py-0.5 font-medium">
                    <CheckCircle2 className="w-3 h-3" /> Earned
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300 px-2.5 py-0.5 font-medium">
                    <RotateCcw className="w-3 h-3" /> Previously Earned / Revoked
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400 px-2.5 py-0.5 font-medium">
                    <Lock className="w-3 h-3" /> Unearned
                  </span>
                </div>
              </div>

              {badgesQuery.isLoading ? (
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-center text-sm text-slate-500">
                  Loading badge gallery...
                </div>
              ) : badgesQuery.isError ? (
                <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 p-4 text-sm text-rose-700 dark:text-rose-300">
                  {extractApiErrorMessage(badgesQuery.error, "Unable to load badges.")}
                </div>
              ) : (badgesQuery.data?.badges || []).length === 0 ? (
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-center text-sm text-slate-500">
                  No badges are currently configured.
                </div>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {(badgesQuery.data?.badges || []).map((item) => {
                    const isRevoked = !item.is_earned && item.ever_earned;
                    const progressPct =
                      item.target_progress > 0
                        ? Math.min(
                            100,
                            Math.round((item.current_progress / item.target_progress) * 100)
                          )
                        : 0;
                    return (
                      <article
                        key={item.badge.code}
                        className={`rounded-xl border p-4 flex flex-col justify-between gap-3 transition-colors ${
                          item.is_earned
                            ? "border-emerald-200 bg-emerald-50/40 dark:border-emerald-900 dark:bg-emerald-950/20"
                            : isRevoked
                              ? "border-amber-200 bg-amber-50/40 dark:border-amber-900 dark:bg-amber-950/20"
                              : "border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
                        }`}
                      >
                        <div className="space-y-2">
                          <div className="flex items-start justify-between gap-2">
                            <div
                              className={`rounded-xl p-2 ${
                                item.is_earned
                                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-300"
                                  : isRevoked
                                    ? "bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-300"
                                    : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                              }`}
                            >
                              {renderBadgeIcon(item.badge.icon_key)}
                            </div>
                            {item.is_earned ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-200 px-2 py-0.5 text-[11px] font-semibold">
                                <CheckCircle2 className="w-3 h-3" /> Earned
                              </span>
                            ) : isRevoked ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-900/60 dark:text-amber-200 px-2 py-0.5 text-[11px] font-semibold">
                                <XCircle className="w-3 h-3" /> Revoked
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400 px-2 py-0.5 text-[11px] font-medium">
                                <Lock className="w-3 h-3" /> Unearned
                              </span>
                            )}
                          </div>

                          <div>
                            <h4 className="text-sm font-semibold">{item.badge.name}</h4>
                            <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
                              {item.badge.description}
                            </p>
                          </div>
                        </div>

                        <div className="space-y-1.5 pt-2 border-t border-slate-100 dark:border-slate-800">
                          <div className="flex items-center justify-between text-[11px] text-slate-600 dark:text-slate-400">
                            <span>
                              Progress: {item.current_progress} / {item.target_progress}
                            </span>
                            <span>{progressPct}%</span>
                          </div>
                          <div className="h-1.5 w-full rounded-full bg-slate-200/70 dark:bg-slate-800 overflow-hidden">
                            <div
                              className={`h-full rounded-full ${
                                item.is_earned
                                  ? "bg-emerald-500"
                                  : isRevoked
                                    ? "bg-amber-500"
                                    : "bg-indigo-500"
                              }`}
                              style={{ width: `${progressPct}%` }}
                            />
                          </div>
                          {item.is_earned && item.last_awarded_at && (
                            <p className="text-[11px] text-emerald-700 dark:text-emerald-300">
                              Earned on {formatDate(item.last_awarded_at)}
                            </p>
                          )}
                          {isRevoked && item.last_revoked_at && (
                            <p className="text-[11px] text-amber-700 dark:text-amber-300">
                              Previously earned {formatDate(item.first_awarded_at)} • Revoked{" "}
                              {formatDate(item.last_revoked_at)}
                            </p>
                          )}
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </section>
          </div>
        )}

        {/* CONTRIBUTION HISTORY TAB */}
        {summaryQuery.isSuccess && isEligible && activeTab === "contributions" && (
          <section className="space-y-4">
            <div className="flex flex-wrap gap-3 items-center">
              <select
                aria-label="Filter contributions by module"
                value={moduleFilter}
                onChange={(e) => {
                  setModuleFilter(e.target.value);
                  setContribPage(1);
                }}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Modules</option>
                {(Object.keys(MODULE_LABELS) as ContributionModule[]).map((mod) => (
                  <option key={mod} value={mod}>
                    {MODULE_LABELS[mod]}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter contributions by status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setContribPage(1);
                }}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Statuses</option>
                <option value="AWARDED">Awarded</option>
                <option value="REVOKED">Revoked</option>
              </select>
            </div>

            {contributionsQuery.isLoading ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-center text-sm text-slate-500">
                Loading contribution history...
              </div>
            ) : contributionsQuery.isError ? (
              <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 p-4 text-sm text-rose-700 dark:text-rose-300">
                {extractApiErrorMessage(
                  contributionsQuery.error,
                  "Unable to load contribution history."
                )}
              </div>
            ) : (contributionsQuery.data?.contributions || []).length === 0 ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
                No contributions found for the selected filters.
              </div>
            ) : (
              <div className="space-y-3">
                <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-3 font-medium">Contribution</th>
                        <th className="px-4 py-3 font-medium">Module</th>
                        <th className="px-4 py-3 font-medium">Points</th>
                        <th className="px-4 py-3 font-medium">Status</th>
                        <th className="px-4 py-3 font-medium">Date</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {(contributionsQuery.data?.contributions || []).map((row) => (
                        <tr key={row.id} className="align-top">
                          <td className="px-4 py-3">
                            <p className="font-medium text-slate-900 dark:text-slate-100">
                              {row.summary}
                            </p>
                            <p className="text-xs text-slate-500 mt-0.5">
                              {SOURCE_TYPE_LABELS[row.source_entity_type] || row.source_entity_type}
                            </p>
                            {row.status === "REVOKED" && row.revocation_reason && (
                              <p className="mt-1 text-xs text-rose-700 dark:text-rose-300">
                                Revocation reason: {row.revocation_reason}
                              </p>
                            )}
                            {row.status === "AWARDED" && row.reinstatement_reason && (
                              <p className="mt-1 text-xs text-indigo-700 dark:text-indigo-300">
                                Reinstatement note: {row.reinstatement_reason}
                              </p>
                            )}
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300 whitespace-nowrap">
                            {MODULE_LABELS[row.module] || row.module}
                          </td>
                          <td className="px-4 py-3 font-semibold whitespace-nowrap">
                            <span
                              className={
                                row.status === "AWARDED"
                                  ? "text-emerald-700 dark:text-emerald-300"
                                  : "text-slate-400 line-through"
                              }
                            >
                              +{row.points_awarded}
                            </span>
                          </td>
                          <td className="px-4 py-3 whitespace-nowrap">
                            <span
                              className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                CONTRIB_STATUS_CLASSES[row.status]
                              }`}
                            >
                              {row.status}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                            {formatDate(row.created_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {contributionsQuery.data && contributionsQuery.data.pagination.pages > 1 && (
                  <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
                    <span>
                      Page {contributionsQuery.data.pagination.page} of{" "}
                      {contributionsQuery.data.pagination.pages} (
                      {contributionsQuery.data.pagination.total} total)
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={contribPage <= 1}
                        onClick={() => setContribPage((p) => Math.max(1, p - 1))}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 disabled:opacity-40"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" /> Previous
                      </button>
                      <button
                        type="button"
                        disabled={contribPage >= contributionsQuery.data.pagination.pages}
                        onClick={() => setContribPage((p) => p + 1)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 disabled:opacity-40"
                      >
                        Next <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>
        )}

        {/* BADGE HISTORY TAB */}
        {summaryQuery.isSuccess && isEligible && activeTab === "badge-history" && (
          <section className="space-y-4">
            <div className="flex flex-wrap gap-3 items-center">
              <select
                aria-label="Filter badge history by action"
                value={actionFilter}
                onChange={(e) => {
                  setActionFilter(e.target.value);
                  setHistoryPage(1);
                }}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">All Actions</option>
                <option value="EARNED">Earned</option>
                <option value="REVOKED">Revoked</option>
                <option value="REINSTATED">Reinstated</option>
              </select>
            </div>

            {badgeHistoryQuery.isLoading ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-center text-sm text-slate-500">
                Loading badge history...
              </div>
            ) : badgeHistoryQuery.isError ? (
              <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 p-4 text-sm text-rose-700 dark:text-rose-300">
                {extractApiErrorMessage(badgeHistoryQuery.error, "Unable to load badge history.")}
              </div>
            ) : (badgeHistoryQuery.data?.history || []).length === 0 ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
                No badge transitions recorded yet.
              </div>
            ) : (
              <div className="space-y-3">
                <ul className="space-y-2.5">
                  {(badgeHistoryQuery.data?.history || []).map((entry) => (
                    <li
                      key={entry.id}
                      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-start justify-between gap-3"
                    >
                      <div className="flex items-start gap-3">
                        <History className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-sm">
                              {entry.badge_name || entry.badge_code || "Badge"}
                            </span>
                            <span
                              className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                                ACTION_BADGE_CLASSES[entry.action]
                              }`}
                            >
                              {entry.action}
                            </span>
                          </div>
                          {entry.reason && (
                            <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                              {entry.reason}
                            </p>
                          )}
                        </div>
                      </div>
                      <span className="text-xs text-slate-500 whitespace-nowrap">
                        {formatDate(entry.created_at)}
                      </span>
                    </li>
                  ))}
                </ul>

                {badgeHistoryQuery.data && badgeHistoryQuery.data.pagination.pages > 1 && (
                  <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
                    <span>
                      Page {badgeHistoryQuery.data.pagination.page} of{" "}
                      {badgeHistoryQuery.data.pagination.pages}
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={historyPage <= 1}
                        onClick={() => setHistoryPage((p) => Math.max(1, p - 1))}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 disabled:opacity-40"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" /> Previous
                      </button>
                      <button
                        type="button"
                        disabled={historyPage >= badgeHistoryQuery.data.pagination.pages}
                        onClick={() => setHistoryPage((p) => p + 1)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 disabled:opacity-40"
                      >
                        Next <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>
        )}

        {/* HOW POINTS WORK TAB (DYNAMIC FROM /reputation/rules) */}
        {summaryQuery.isSuccess && activeTab === "rules" && (
          <section className="space-y-6">
            {rulesQuery.isLoading ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-center text-sm text-slate-500">
                Loading reputation rules and badge criteria...
              </div>
            ) : rulesQuery.isError ? (
              <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 p-4 text-sm text-rose-700 dark:text-rose-300">
                {extractApiErrorMessage(rulesQuery.error, "Unable to load reputation rules.")}
              </div>
            ) : rulesQuery.data ? (
              <>
                <div className="rounded-2xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/60 dark:bg-indigo-950/30 p-5 space-y-2">
                  <h3 className="text-sm font-semibold flex items-center gap-2 text-indigo-800 dark:text-indigo-200">
                    <Clock className="w-4 h-4" />
                    Policy &amp; {rulesQuery.data.policy.resource_exchange_cooldown_days}-Day
                    Resource Exchange Cooldown
                  </h3>
                  <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
                    {rulesQuery.data.policy.cooldown_scope}
                  </p>
                  <ul className="text-xs text-slate-600 dark:text-slate-400 list-disc pl-5 space-y-1 pt-1">
                    <li>Eligible recipients: active {rulesQuery.data.policy.eligible_role} accounts only.</li>
                    <li>
                      Manual administrator awards{" "}
                      {rulesQuery.data.policy.manual_award_counts_toward_milestones
                        ? "count toward milestone point badges"
                        : "do not count toward milestone point badges"}
                      , and{" "}
                      {rulesQuery.data.policy.manual_award_counts_toward_all_rounder
                        ? "count toward the All-Rounder badge."
                        : "do not count toward the All-Rounder badge."}
                    </li>
                    <li>
                      Uploading an academic resource alone does not earn points — administrator
                      verification is required.
                    </li>
                  </ul>
                </div>

                <div className="space-y-3">
                  <h3 className="text-base font-semibold">Point-Awarding Rules</h3>
                  {rulesQuery.data.rules.length === 0 ? (
                    <p className="text-sm text-slate-500">No reputation rules configured yet.</p>
                  ) : (
                    <div className="grid gap-3 md:grid-cols-2">
                      {rulesQuery.data.rules.map((rule) => (
                        <div
                          key={rule.code}
                          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex items-start justify-between gap-3"
                        >
                          <div className="space-y-1">
                            <p className="text-sm font-semibold">{rule.name}</p>
                            <p className="text-xs text-slate-600 dark:text-slate-400">
                              {rule.description}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              Module: {MODULE_LABELS[rule.module] || rule.module}
                              {rule.cooldown_days !== null
                                ? ` • ${rule.cooldown_days}-day pair cooldown`
                                : ""}
                            </p>
                          </div>
                          <span className="shrink-0 rounded-full bg-indigo-50 dark:bg-indigo-950/70 text-indigo-700 dark:text-indigo-300 px-3 py-1 text-xs font-bold">
                            {rule.min_points !== null && rule.max_points !== null
                              ? `+${rule.min_points} to +${rule.max_points}`
                              : `+${rule.points}`}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="space-y-3">
                  <h3 className="text-base font-semibold">Badge Criteria</h3>
                  {rulesQuery.data.badges.length === 0 ? (
                    <p className="text-sm text-slate-500">No badges configured yet.</p>
                  ) : (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {rulesQuery.data.badges.map((badge) => (
                        <div
                          key={badge.code}
                          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex items-start gap-3"
                        >
                          <div className="rounded-lg bg-slate-100 dark:bg-slate-800 p-2 text-indigo-600 dark:text-indigo-400">
                            {renderBadgeIcon(badge.icon_key, "w-4 h-4")}
                          </div>
                          <div>
                            <p className="text-sm font-semibold">{badge.name}</p>
                            <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
                              {badge.description}
                            </p>
                            <p className="text-[11px] uppercase tracking-wider text-slate-400 mt-1">
                              {badge.category}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            ) : null}
          </section>
        )}
      </div>
    </AppLayout>
  );
}
