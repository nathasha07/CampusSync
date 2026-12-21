import type { DepartmentSummary } from "./auth";

export type BulletinType = "NOTICE" | "EVENT";
export type BulletinStatus = "DRAFT" | "PUBLISHED" | "EXPIRED" | "ARCHIVED" | "CANCELLED";
export type NoticePriority = "NORMAL" | "IMPORTANT" | "URGENT";

export interface NoticeDetails {
  priority: NoticePriority;
  is_pinned: boolean;
  attachment_url: string | null;
}

export interface EventDetails {
  organizer: string;
  venue: string;
  start_at: string;
  end_at: string;
  registration_url: string | null;
  registration_deadline: string | null;
  poster_url: string | null;
}

export interface BulletinItem {
  id: number;
  content_type: BulletinType;
  title: string;
  description: string;
  category: string;
  author_id: number;
  author_name: string | null;
  author_role: string | null;
  department: DepartmentSummary | null;
  target_audience: string;
  published_at: string | null;
  expires_at: string;
  status: BulletinStatus;
  moderation_note: string | null;
  is_read: boolean;
  created_at: string | null;
  notice?: NoticeDetails;
  event?: EventDetails;
}

export interface NotificationItem {
  id: number;
  category: string;
  title: string;
  message: string;
  link_path: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string | null;
}

export const NOTICE_CATEGORIES = [
  "OFFICIAL",
  "CIRCULAR",
  "ACADEMIC",
  "EXAMINATION",
  "DEPARTMENT",
  "ADMINISTRATIVE",
  "GENERAL",
];

export const EVENT_CATEGORIES = [
  "WORKSHOP",
  "SEMINAR",
  "HACKATHON",
  "COMPETITION",
  "CULTURAL",
  "SPORTS",
  "CLUB",
  "WEBINAR",
  "PLACEMENT",
  "DEPARTMENT",
];
