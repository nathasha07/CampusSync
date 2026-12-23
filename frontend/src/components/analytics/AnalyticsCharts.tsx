import type { ReactNode } from "react";

export type MetricScope = "Current" | "Selected Period" | "All-time";

const SCOPE_STYLES: Record<MetricScope, string> = {
  Current: "bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800",
  "Selected Period":
    "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800",
  "All-time":
    "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
};

export const CHART_COLORS = [
  "#4f46e5", // indigo-600
  "#0ea5e9", // sky-500
  "#10b981", // emerald-500
  "#f59e0b", // amber-500
  "#ec4899", // pink-500
  "#8b5cf6", // violet-500
  "#14b8a6", // teal-500
  "#f43f5e", // rose-500
];

export function ScopeBadge({ scope }: { scope: MetricScope }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold leading-none ${SCOPE_STYLES[scope]}`}
    >
      {scope}
    </span>
  );
}

export function AnalyticsKpiCard({
  label,
  value,
  hint,
  scope,
  icon,
}: {
  label: string;
  value: string | number;
  hint?: string;
  scope?: MetricScope;
  icon?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm flex flex-col justify-between gap-2">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-slate-600 dark:text-slate-400">{label}</span>
        {icon && <span className="text-indigo-600 dark:text-indigo-400 shrink-0">{icon}</span>}
      </div>
      <p className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
        {value}
      </p>
      <div className="flex flex-wrap items-center justify-between gap-2">
        {hint ? (
          <span className="text-[11px] text-slate-500 dark:text-slate-400">{hint}</span>
        ) : (
          <span />
        )}
        {scope && <ScopeBadge scope={scope} />}
      </div>
    </div>
  );
}

export interface BarDatum {
  label: string;
  value: number;
  color?: string;
  hint?: string;
}

export function HorizontalBarChart({
  title,
  items,
  emptyText = "No data available for this selection.",
  valueSuffix = "",
  showShare = false,
  scope,
}: {
  title: string;
  items: BarDatum[];
  emptyText?: string;
  valueSuffix?: string;
  showShare?: boolean;
  scope?: MetricScope;
}) {
  const maxVal = Math.max(...items.map((i) => i.value), 0);
  const totalVal = items.reduce((acc, i) => acc + i.value, 0);

  return (
    <figure
      aria-label={title}
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
    >
      <figcaption className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</span>
        {scope && <ScopeBadge scope={scope} />}
      </figcaption>
      {items.length === 0 || maxVal <= 0 ? (
        <p className="py-6 text-center text-xs text-slate-500 dark:text-slate-400">{emptyText}</p>
      ) : (
        <ul className="space-y-2.5">
          {items.map((item, idx) => {
            const widthPct = maxVal > 0 ? Math.max((item.value / maxVal) * 100, 0) : 0;
            const sharePct = totalVal > 0 ? ((item.value / totalVal) * 100).toFixed(1) : "0.0";
            const fill = item.color || CHART_COLORS[idx % CHART_COLORS.length];
            return (
              <li key={`${item.label}-${idx}`} className="space-y-1">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300 truncate">
                    {item.label}
                  </span>
                  <span className="shrink-0 tabular-nums text-slate-600 dark:text-slate-400">
                    {item.value.toLocaleString()}
                    {valueSuffix}
                    {showShare ? ` (${sharePct}%)` : ""}
                  </span>
                </div>
                <div
                  className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden"
                  role="progressbar"
                  aria-label={item.label}
                  aria-valuenow={item.value}
                  aria-valuemin={0}
                  aria-valuemax={maxVal}
                >
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{ width: `${widthPct}%`, backgroundColor: fill }}
                  />
                </div>
                {item.hint && (
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">{item.hint}</p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </figure>
  );
}

export interface GroupedBarItem {
  label: string;
  primary: number;
  secondary: number;
}

export function GroupedBarChart({
  title,
  items,
  primaryLabel,
  secondaryLabel,
  primaryColor = "#4f46e5",
  secondaryColor = "#10b981",
  emptyText = "No department data available.",
  scope,
}: {
  title: string;
  items: GroupedBarItem[];
  primaryLabel: string;
  secondaryLabel: string;
  primaryColor?: string;
  secondaryColor?: string;
  emptyText?: string;
  scope?: MetricScope;
}) {
  const maxVal = Math.max(...items.flatMap((i) => [i.primary, i.secondary]), 0);

  return (
    <figure
      aria-label={title}
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
    >
      <figcaption className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</span>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600 dark:text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: primaryColor }} />
            {primaryLabel}
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: secondaryColor }} />
            {secondaryLabel}
          </span>
          {scope && <ScopeBadge scope={scope} />}
        </div>
      </figcaption>
      {items.length === 0 ? (
        <p className="py-6 text-center text-xs text-slate-500 dark:text-slate-400">{emptyText}</p>
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const pWidth = maxVal > 0 ? (item.primary / maxVal) * 100 : 0;
            const sWidth = maxVal > 0 ? (item.secondary / maxVal) * 100 : 0;
            return (
              <div key={item.label} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-700 dark:text-slate-300">
                    {item.label}
                  </span>
                  <span className="tabular-nums text-slate-500 dark:text-slate-400">
                    {item.primary} / {item.secondary}
                  </span>
                </div>
                <div className="space-y-1">
                  <div className="h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${pWidth}%`, backgroundColor: primaryColor }}
                      aria-label={`${item.label} ${primaryLabel}: ${item.primary}`}
                    />
                  </div>
                  <div className="h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${sWidth}%`, backgroundColor: secondaryColor }}
                      aria-label={`${item.label} ${secondaryLabel}: ${item.secondary}`}
                    />
                  </div>
                </div>
              </div>
            );
          })}
          {maxVal === 0 && (
            <p className="text-[11px] text-slate-500 dark:text-slate-400 text-center">
              All counts are currently zero.
            </p>
          )}
        </div>
      )}
    </figure>
  );
}

export interface SegmentDatum {
  label: string;
  value: number;
  color?: string;
}

export function StackedBarChart({
  title,
  segments,
  emptyText = "No records for this period.",
  scope,
}: {
  title: string;
  segments: SegmentDatum[];
  emptyText?: string;
  scope?: MetricScope;
}) {
  const total = segments.reduce((acc, s) => acc + s.value, 0);

  return (
    <figure
      aria-label={title}
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
    >
      <figcaption className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</span>
        {scope && <ScopeBadge scope={scope} />}
      </figcaption>
      {total <= 0 ? (
        <p className="py-5 text-center text-xs text-slate-500 dark:text-slate-400">{emptyText}</p>
      ) : (
        <div className="space-y-3">
          <div className="flex h-5 w-full rounded-lg overflow-hidden bg-slate-100 dark:bg-slate-800">
            {segments
              .filter((s) => s.value > 0)
              .map((seg, idx) => {
                const pct = (seg.value / total) * 100;
                const fill = seg.color || CHART_COLORS[idx % CHART_COLORS.length];
                return (
                  <div
                    key={`${seg.label}-${idx}`}
                    title={`${seg.label}: ${seg.value} (${pct.toFixed(1)}%)`}
                    style={{ width: `${pct}%`, backgroundColor: fill }}
                    className="h-full transition-all duration-300"
                  />
                );
              })}
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs">
            {segments.map((seg, idx) => {
              const pct = ((seg.value / total) * 100).toFixed(1);
              const fill = seg.color || CHART_COLORS[idx % CHART_COLORS.length];
              return (
                <div key={`${seg.label}-${idx}`} className="inline-flex items-center gap-1.5">
                  <span
                    className="w-2.5 h-2.5 rounded-sm shrink-0"
                    style={{ backgroundColor: fill }}
                  />
                  <span className="text-slate-700 dark:text-slate-300">{seg.label}:</span>
                  <span className="font-semibold tabular-nums">
                    {seg.value} ({pct}%)
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </figure>
  );
}

export function DonutChart({
  title,
  segments,
  centerLabel = "Total",
  emptyText = "No records to display.",
  scope,
}: {
  title: string;
  segments: SegmentDatum[];
  centerLabel?: string;
  emptyText?: string;
  scope?: MetricScope;
}) {
  const total = segments.reduce((acc, s) => acc + s.value, 0);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;

  let cumulativeOffset = 0;

  return (
    <figure
      aria-label={title}
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
    >
      <figcaption className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</span>
        {scope && <ScopeBadge scope={scope} />}
      </figcaption>
      {total <= 0 ? (
        <p className="py-8 text-center text-xs text-slate-500 dark:text-slate-400">{emptyText}</p>
      ) : (
        <div className="flex flex-col sm:flex-row items-center gap-5">
          <svg
            viewBox="0 0 112 112"
            className="w-32 h-32 shrink-0"
            role="img"
            aria-label={`${title}: ${total} total`}
          >
            <circle
              cx="56"
              cy="56"
              r={radius}
              fill="none"
              strokeWidth="16"
              className="stroke-slate-100 dark:stroke-slate-800"
            />
            <g transform="rotate(-90 56 56)">
              {segments
                .filter((s) => s.value > 0)
                .map((seg, idx) => {
                  const dashLen = (seg.value / total) * circumference;
                  const dashOffset = -cumulativeOffset;
                  cumulativeOffset += dashLen;
                  const fill = seg.color || CHART_COLORS[idx % CHART_COLORS.length];
                  return (
                    <circle
                      key={`${seg.label}-${idx}`}
                      cx="56"
                      cy="56"
                      r={radius}
                      fill="none"
                      stroke={fill}
                      strokeWidth="16"
                      strokeDasharray={`${dashLen} ${circumference}`}
                      strokeDashoffset={dashOffset}
                    >
                      <title>
                        {seg.label}: {seg.value} ({((seg.value / total) * 100).toFixed(1)}%)
                      </title>
                    </circle>
                  );
                })}
            </g>
            <text
              x="56"
              y="52"
              textAnchor="middle"
              className="fill-slate-900 dark:fill-slate-100 text-[18px] font-bold"
            >
              {total.toLocaleString()}
            </text>
            <text
              x="56"
              y="66"
              textAnchor="middle"
              className="fill-slate-500 dark:fill-slate-400 text-[9px] uppercase tracking-wider"
            >
              {centerLabel}
            </text>
          </svg>

          <ul className="w-full space-y-1.5 text-xs">
            {segments.map((seg, idx) => {
              const pct = ((seg.value / total) * 100).toFixed(1);
              const fill = seg.color || CHART_COLORS[idx % CHART_COLORS.length];
              return (
                <li
                  key={`${seg.label}-${idx}`}
                  className="flex items-center justify-between gap-2"
                >
                  <span className="inline-flex items-center gap-2 text-slate-700 dark:text-slate-300 truncate">
                    <span
                      className="w-2.5 h-2.5 rounded-sm shrink-0"
                      style={{ backgroundColor: fill }}
                    />
                    <span className="truncate">{seg.label}</span>
                  </span>
                  <span className="font-semibold tabular-nums shrink-0">
                    {seg.value} ({pct}%)
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </figure>
  );
}

export interface TrendSeries {
  key: string;
  label: string;
  color: string;
  points: Array<{ date: string; value: number }>;
}

export function TrendLineChart({
  title,
  series,
  emptyText = "No activity recorded in this date range.",
  scope,
}: {
  title: string;
  series: TrendSeries[];
  emptyText?: string;
  scope?: MetricScope;
}) {
  const allDates = Array.from(
    new Set(series.flatMap((s) => s.points.map((p) => p.date)))
  ).sort();
  const maxVal = Math.max(
    ...series.flatMap((s) => s.points.map((p) => p.value)),
    0
  );

  const width = 560;
  const height = 180;
  const padLeft = 36;
  const padRight = 16;
  const padTop = 16;
  const padBottom = 30;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const getX = (idx: number) =>
    allDates.length <= 1 ? padLeft + plotW / 2 : padLeft + (idx / (allDates.length - 1)) * plotW;
  const getY = (val: number) =>
    maxVal <= 0 ? padTop + plotH : padTop + plotH - (val / maxVal) * plotH;

  const yTicks = maxVal <= 0 ? [0] : Array.from(new Set([0, Math.ceil(maxVal / 2), maxVal]));

  return (
    <figure
      aria-label={title}
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
    >
      <figcaption className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</span>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600 dark:text-slate-400">
          {series.map((s) => (
            <span key={s.key} className="inline-flex items-center gap-1">
              <span className="w-2.5 h-0.5 rounded-full" style={{ backgroundColor: s.color }} />
              {s.label}
            </span>
          ))}
          {scope && <ScopeBadge scope={scope} />}
        </div>
      </figcaption>

      {allDates.length === 0 || maxVal <= 0 ? (
        <p className="py-10 text-center text-xs text-slate-500 dark:text-slate-400">{emptyText}</p>
      ) : (
        <div className="w-full overflow-x-auto">
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="w-full min-w-[320px] h-44"
            role="img"
            aria-label={`${title} (${allDates.length} observed day${allDates.length === 1 ? "" : "s"})`}
          >
            {yTicks.map((tick) => {
              const y = getY(tick);
              return (
                <g key={tick}>
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={width - padRight}
                    y2={y}
                    className="stroke-slate-200 dark:stroke-slate-800"
                    strokeDasharray="3 3"
                  />
                  <text
                    x={padLeft - 6}
                    y={y + 4}
                    textAnchor="end"
                    className="fill-slate-500 dark:fill-slate-400 text-[10px]"
                  >
                    {tick}
                  </text>
                </g>
              );
            })}

            {series.map((s) => {
              const pointMap = new Map(s.points.map((p) => [p.date, p.value]));
              const coords = allDates.map((d, i) => ({
                date: d,
                val: pointMap.get(d) ?? 0,
                x: getX(i),
                y: getY(pointMap.get(d) ?? 0),
              }));
              const linePath = coords.map((c) => `${c.x},${c.y}`).join(" ");
              const areaPath =
                coords.length > 1
                  ? `M ${coords[0].x},${padTop + plotH} L ${coords
                      .map((c) => `${c.x},${c.y}`)
                      .join(" L ")} L ${coords[coords.length - 1].x},${padTop + plotH} Z`
                  : "";

              return (
                <g key={s.key}>
                  {series.length === 1 && areaPath && (
                    <path d={areaPath} fill={s.color} fillOpacity={0.12} />
                  )}
                  {coords.length > 1 && (
                    <polyline
                      fill="none"
                      stroke={s.color}
                      strokeWidth="2.2"
                      strokeLinejoin="round"
                      strokeLinecap="round"
                      points={linePath}
                    />
                  )}
                  {coords.map((c) => (
                    <circle key={`${s.key}-${c.date}`} cx={c.x} cy={c.y} r="3.2" fill={s.color}>
                      <title>
                        {s.label} • {c.date}: {c.val}
                      </title>
                    </circle>
                  ))}
                </g>
              );
            })}

            {allDates.length > 0 && (
              <>
                <text
                  x={getX(0)}
                  y={height - 8}
                  textAnchor={allDates.length === 1 ? "middle" : "start"}
                  className="fill-slate-500 dark:fill-slate-400 text-[10px]"
                >
                  {allDates[0]}
                </text>
                {allDates.length > 1 && (
                  <text
                    x={getX(allDates.length - 1)}
                    y={height - 8}
                    textAnchor="end"
                    className="fill-slate-500 dark:fill-slate-400 text-[10px]"
                  >
                    {allDates[allDates.length - 1]}
                  </text>
                )}
              </>
            )}
          </svg>
          <p className="sr-only">
            Observed dates from {allDates[0]} to {allDates[allDates.length - 1]}.
          </p>
        </div>
      )}
    </figure>
  );
}
