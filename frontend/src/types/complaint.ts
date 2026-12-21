import type { DepartmentSummary } from "./auth";

export type ComplaintCategory =
  | "INFRASTRUCTURE"
  | "ELECTRICAL"
  | "INTERNET_IT"
  | "CLASSROOM_FACILITIES"
  | "LABORATORY_FACILITIES"
  | "CLEANLINESS"
  | "SAFETY"
  | "OTHER";

export type ComplaintStatus =
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "ASSIGNED"
  | "IN_PROGRESS"
  | "RESOLVED"
  | "REJECTED"
  | "REOPENED";

export interface ComplaintHistoryItem {
  id: number;
  complaint_id: number;
  actor_user_id: number | null;
  actor_name: string;
  from_status: string | null;
  to_status: string;
  note: string | null;
  created_at: string | null;
}

export interface Complaint {
  id: number;
  reporter_id: number;
  reporter_name: string | null;
  reporter_role: string | null;
  title: string;
  description: string;
  category: ComplaintCategory;
  location_hint: string | null;
  attachment_url: string | null;
  status: ComplaintStatus;
  assigned_department: DepartmentSummary | null;
  assigned_to_user_id: number | null;
  assigned_to_name: string | null;
  staff_response: string | null;
  resolution_remarks: string | null;
  resolved_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  history?: ComplaintHistoryItem[];
}

export interface StaffOption {
  id: number;
  full_name: string;
  email: string;
  role: string;
  designation: string | null;
}

export const COMPLAINT_CATEGORY_LABELS: Record<ComplaintCategory, string> = {
  INFRASTRUCTURE: "Infrastructure",
  ELECTRICAL: "Electrical",
  INTERNET_IT: "Internet & IT",
  CLASSROOM_FACILITIES: "Classroom Facilities",
  LABORATORY_FACILITIES: "Laboratory Facilities",
  CLEANLINESS: "Cleanliness",
  SAFETY: "Safety",
  OTHER: "Other",
};
