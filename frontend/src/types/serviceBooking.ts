import type { DepartmentSummary } from "./auth";

export type ServiceCategory = "VENUE" | "EQUIPMENT" | "FACILITY" | "OTHER";

export type ServiceRequestStatus = "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";

export const SERVICE_CATEGORY_LABELS: Record<ServiceCategory, string> = {
  VENUE: "Venue / Hall",
  EQUIPMENT: "Equipment",
  FACILITY: "Facility / Lab",
  OTHER: "Other",
};

export interface CampusService {
  id: number;
  name: string;
  category: ServiceCategory;
  description: string | null;
  is_active: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface ServiceRequestHistoryItem {
  id: number;
  service_request_id: number;
  actor_user_id: number | null;
  actor_name: string;
  from_status: string | null;
  to_status: string;
  note: string | null;
  created_at: string | null;
}

export interface ServiceRequest {
  id: number;
  requester_id: number;
  requester_name: string | null;
  requester_email: string | null;
  requester_student_id: string | null;
  requester_semester: number | null;
  department: DepartmentSummary | null;
  assigned_hod_user_id: number | null;
  assigned_hod_name: string | null;
  title: string;
  organizing_team: string;
  purpose: string;
  event_description: string;
  event_date: string;
  start_time: string;
  end_time: string;
  venue: string | null;
  additional_requirements: string | null;
  services: Array<{
    id: number;
    name: string;
    category: ServiceCategory;
  }>;
  letter_url: string;
  letter_original_name: string;
  status: ServiceRequestStatus;
  decided_by_user_id: number | null;
  decided_by_name: string | null;
  decided_at: string | null;
  rejection_reason: string | null;
  created_at: string | null;
  updated_at: string | null;
  history?: ServiceRequestHistoryItem[];
}
