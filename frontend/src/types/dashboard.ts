import type { ImportBatch } from "./admin";
import type { AuthUser, DepartmentSummary, FacultyDesignation, SystemRole } from "./auth";

export interface UserProfileDetails extends AuthUser {
  bio: string | null;
  avatar_url: string | null;
  password_changed_at: string | null;
  created_at: string | null;
}

export interface DepartmentStat {
  id: number;
  code: string;
  name: string;
  student_count: number;
  faculty_count: number;
}

export interface AdminDashboardSummary {
  counts: {
    total_students: number;
    total_faculty: number;
    total_hods: number;
    total_admins: number;
    total_departments: number;
  };
  department_stats: DepartmentStat[];
  recent_imports: ImportBatch[];
  module_queues: {
    pending_complaints: number;
    pending_service_requests: number;
    active_resource_listings: number;
    open_lost_found: number;
    active_bulletins: number;
  };
}

export interface FacultyDashboardSummary {
  is_hod: boolean;
  department: DepartmentSummary | null;
  department_student_count: number;
  published_notices: number;
  published_events: number;
  active_rides: number;
  hod_service_requests?: {
    pending: number;
    approved: number;
    rejected: number;
  };
}

export interface StudentDashboardSummary {
  department: DepartmentSummary | null;
  semester: number | null;
  academic_year: number | null;
  activity: {
    active_bulletins: number;
    upcoming_events: number;
    resource_requests: number;
    lost_found_reports: number;
    ride_requests: number;
    open_complaints: number;
    pending_service_requests: number;
    academic_resources: number;
  };
}

export interface DashboardSummaryResponse {
  role: SystemRole;
  designation: FacultyDesignation | null;
  unread_notifications: number;
  summary: AdminDashboardSummary | FacultyDashboardSummary | StudentDashboardSummary;
}
