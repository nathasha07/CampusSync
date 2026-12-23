export interface AnalyticsDateRange {
  date_from: string | null;
  date_to: string | null;
}

export interface AnalyticsDateParams {
  date_from?: string;
  date_to?: string;
}

export interface ActivityTrendPoint {
  date: string;
  complaints: number;
  service_requests: number;
  resource_listings: number;
  academic_resources: number;
  lost_found_items: number;
  rides: number;
  bulletins: number;
  contributions: number;
}

export interface SingleTrendPoint {
  date: string;
  count: number;
}

export interface OverviewAnalyticsResponse {
  date_range: AnalyticsDateRange;
  users: {
    active_students: number;
    active_faculty: number;
    active_hods: number;
    active_admins: number;
    active_total: number;
    inactive_total: number;
    active_departments: number;
    total_departments: number;
  };
  queues: {
    pending_complaints: number;
    pending_service_requests: number;
    active_resource_listings: number;
    open_lost_found: number;
    active_bulletins: number;
  };
  academic_resources: {
    uploads_in_range: number;
    active_uploads: number;
    all_time_downloads: number;
    downloads_scope: "ALL_TIME";
  };
  notifications: {
    total: number;
    read: number;
    unread: number;
    read_rate_pct: number;
  };
  activity_trends: ActivityTrendPoint[];
}

export interface DepartmentAnalyticsItem {
  id: number;
  code: string;
  name: string;
  is_active: boolean;
  student_count: number;
  faculty_count: number;
  has_active_hod: boolean;
  complaints_count: number;
  service_requests_count: number;
  academic_resources_count: number;
}

export interface DepartmentAnalyticsResponse {
  date_range: AnalyticsDateRange;
  include_inactive: boolean;
  totals: {
    departments: number;
    active_students: number;
    active_faculty: number;
    active_hods: number;
    complaints: number;
    service_requests: number;
    academic_resources: number;
  };
  departments: DepartmentAnalyticsItem[];
}

export interface ComplaintAnalyticsResponse {
  date_range: AnalyticsDateRange;
  total: number;
  resolved_count: number;
  open_count: number;
  reopened_count: number;
  unassigned_count: number;
  resolution_rate_pct: number;
  avg_resolution_hours: number | null;
  resolution_sample_count: number;
  by_category: Array<{ category: string; count: number }>;
  by_status: Array<{ status: string; count: number }>;
  by_department: Array<{
    department_id: number | null;
    code: string;
    name: string;
    count: number;
  }>;
  trends: SingleTrendPoint[];
}

export interface ServiceAnalyticsResponse {
  date_range: AnalyticsDateRange;
  total: number;
  by_status: Array<{ status: string; count: number }>;
  rates: {
    approval_rate_pct: number;
    rejection_rate_pct: number;
    cancellation_rate_pct: number;
  };
  avg_decision_hours: number | null;
  decision_sample_count: number;
  catalogue: {
    active_services: number;
    inactive_services: number;
  };
  top_services: Array<{
    service_id: number;
    name: string;
    category: string;
    request_count: number;
  }>;
  by_category: Array<{ category: string; request_count: number }>;
  by_department: Array<{
    department_id: number;
    code: string;
    name: string;
    count: number;
  }>;
  trends: SingleTrendPoint[];
}

export interface ModuleAnalyticsResponse {
  date_range: AnalyticsDateRange;
  resource_exchange: {
    total_listings: number;
    by_preference: Array<{ preference: string; count: number }>;
    by_listing_status: Array<{ status: string; count: number }>;
    total_requests: number;
    by_request_status: Array<{ status: string; count: number }>;
    reports_by_status: Array<{ status: string; count: number }>;
    open_reports: number;
  };
  academic_resources: {
    total_uploads: number;
    active_uploads: number;
    removed_uploads: number;
    verified_count: number;
    unverified_active_count: number;
    verification_rate_pct: number;
    by_type: Array<{ resource_type: string; count: number }>;
    by_extension: Array<{ extension: string; count: number }>;
    all_time_downloads: number;
    downloads_scope: "ALL_TIME";
    total_storage_bytes: number;
    reports_by_status: Array<{ status: string; count: number }>;
    open_reports: number;
  };
  lost_found: {
    total_items: number;
    by_type: Array<{ report_type: string; count: number }>;
    by_status: Array<{ status: string; count: number }>;
    by_category: Array<{ category: string; count: number }>;
    resolved_count: number;
    resolution_rate_pct: number;
    avg_resolution_hours: number | null;
    resolution_sample_count: number;
    total_claims: number;
    claims_by_status: Array<{ status: string; count: number }>;
    suspicious_claims_count: number;
  };
  ride_sharing: {
    total_rides: number;
    by_status: Array<{ status: string; count: number }>;
    total_seats: number;
    seats_booked: number;
    seat_utilization_pct: number;
    verified_routes_count: number;
    verified_routes_pct: number;
    total_requests: number;
    requests_by_status: Array<{ status: string; count: number }>;
  };
  bulletins: {
    total: number;
    by_type: Array<{ content_type: string; count: number }>;
    by_status: Array<{ status: string; count: number }>;
    by_category: Array<{ category: string; count: number }>;
    pinned_notices: number;
    recorded_reads: number;
    unique_readers: number;
  };
  notifications: {
    total: number;
    read: number;
    unread: number;
    read_rate_pct: number;
    avg_read_hours: number | null;
    by_category: Array<{
      category: string;
      read: number;
      unread: number;
      total: number;
      read_rate_pct: number;
    }>;
  };
  reputation: {
    total_events: number;
    awarded_events: number;
    revoked_events: number;
    total_awarded_points: number;
    contributing_students_count: number;
    by_module: Array<{ module: string; events: number; points: number }>;
    by_rule: Array<{ rule_code: string; events: number; points: number }>;
    active_badges_count: number;
    badge_history_by_action: Array<{ action: string; count: number }>;
  };
}
