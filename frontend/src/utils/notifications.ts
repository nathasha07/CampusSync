const CATEGORY_LABELS: Record<string, string> = {
  COMPLAINT: "Complaints",
  SERVICE_BOOKING: "Service Booking",
  RESOURCE_EXCHANGE: "Resource Exchange",
  LOST_FOUND: "Lost & Found",
  RIDE_SHARING: "Ride Sharing",
  ACADEMIC_RESOURCE: "Academic Resources",
  REPUTATION: "Reputation",
  NOTICE: "Notice",
  EVENT: "Event",
};

export function isSafeInternalPath(linkPath: string | null | undefined): linkPath is string {
  if (!linkPath || typeof linkPath !== "string") return false;
  const trimmed = linkPath.trim();
  if (!trimmed || trimmed.length > 200) return false;
  if (!trimmed.startsWith("/") || trimmed.startsWith("//")) return false;
  if (trimmed.includes("\\")) return false;
  for (let i = 0; i < trimmed.length; i++) {
    const code = trimmed.charCodeAt(i);
    if (code < 32 || code === 127) return false;
  }
  return true;
}

export function formatNotificationCategory(category: string): string {
  const key = category.trim().toUpperCase();
  if (CATEGORY_LABELS[key]) return CATEGORY_LABELS[key];
  return key
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0) + part.slice(1).toLowerCase())
    .join(" ");
}

export function formatNotificationTimestamp(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";

  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec >= 0 && diffSec < 60) return "Just now";
  if (diffSec >= 60 && diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec >= 3600 && diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec >= 86400 && diffSec < 172800) return "Yesterday";

  return date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: date.getFullYear() !== new Date().getFullYear() ? "numeric" : undefined,
  });
}
