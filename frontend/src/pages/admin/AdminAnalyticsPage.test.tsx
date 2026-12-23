import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProtectedRoute } from "../../components/ProtectedRoute";
import * as AuthContextModule from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import * as analyticsService from "../../services/analyticsService";
import type {
  ComplaintAnalyticsResponse,
  DepartmentAnalyticsResponse,
  ModuleAnalyticsResponse,
  OverviewAnalyticsResponse,
  ServiceAnalyticsResponse,
} from "../../types/analytics";
import type { AuthUser } from "../../types/auth";
import { AdminAnalyticsPage } from "./AdminAnalyticsPage";

const adminUser: AuthUser = {
  id: 1,
  email: "admin@campus.edu",
  role: "ADMINISTRATOR",
  designation: null,
  is_active: true,
  must_change_password: false,
  full_name: "Campus Admin",
  phone: null,
  department: null,
  student_id: null,
  semester: null,
  academic_year: null,
  admission_year: null,
  gender: null,
  faculty_id: null,
  last_login_at: null,
};

const studentUser: AuthUser = {
  ...adminUser,
  id: 2,
  email: "student@campus.edu",
  role: "STUDENT",
  full_name: "Aarav Student",
};

const sampleOverview: OverviewAnalyticsResponse = {
  date_range: { date_from: "2026-12-01", date_to: "2026-12-22" },
  users: {
    active_students: 120,
    active_faculty: 18,
    active_hods: 4,
    active_admins: 2,
    active_total: 140,
    inactive_total: 5,
    active_departments: 4,
    total_departments: 5,
  },
  queues: {
    pending_complaints: 7,
    pending_service_requests: 3,
    active_resource_listings: 14,
    open_lost_found: 2,
    active_bulletins: 6,
  },
  academic_resources: {
    uploads_in_range: 19,
    active_uploads: 17,
    all_time_downloads: 342,
    downloads_scope: "ALL_TIME",
  },
  notifications: {
    total: 80,
    read: 60,
    unread: 20,
    read_rate_pct: 75.0,
  },
  activity_trends: [
    {
      date: "2026-12-10",
      complaints: 2,
      service_requests: 3,
      resource_listings: 1,
      academic_resources: 4,
      lost_found_items: 1,
      rides: 2,
      bulletins: 1,
      contributions: 5,
    },
    {
      date: "2026-12-11",
      complaints: 1,
      service_requests: 2,
      resource_listings: 2,
      academic_resources: 3,
      lost_found_items: 0,
      rides: 1,
      bulletins: 0,
      contributions: 3,
    },
  ],
};

const sampleDepartments: DepartmentAnalyticsResponse = {
  date_range: { date_from: "2026-12-01", date_to: "2026-12-22" },
  include_inactive: false,
  totals: {
    departments: 2,
    active_students: 120,
    active_faculty: 18,
    active_hods: 2,
    complaints: 6,
    service_requests: 9,
    academic_resources: 19,
  },
  departments: [
    {
      id: 1,
      code: "CSE",
      name: "Computer Science",
      is_active: true,
      student_count: 70,
      faculty_count: 10,
      has_active_hod: true,
      complaints_count: 4,
      service_requests_count: 5,
      academic_resources_count: 12,
    },
    {
      id: 2,
      code: "ECE",
      name: "Electronics",
      is_active: true,
      student_count: 50,
      faculty_count: 8,
      has_active_hod: true,
      complaints_count: 2,
      service_requests_count: 4,
      academic_resources_count: 7,
    },
  ],
};

const sampleComplaints: ComplaintAnalyticsResponse = {
  date_range: { date_from: "2026-12-01", date_to: "2026-12-22" },
  total: 8,
  resolved_count: 4,
  open_count: 4,
  reopened_count: 1,
  unassigned_count: 2,
  resolution_rate_pct: 50.0,
  avg_resolution_hours: 6.5,
  resolution_sample_count: 4,
  by_category: [{ category: "ELECTRICAL", count: 5 }],
  by_status: [
    { status: "RESOLVED", count: 4 },
    { status: "SUBMITTED", count: 4 },
  ],
  by_department: [{ department_id: 1, code: "CSE", name: "Computer Science", count: 4 }],
  trends: [{ date: "2026-12-10", count: 5 }],
};

const sampleServices: ServiceAnalyticsResponse = {
  date_range: { date_from: "2026-12-01", date_to: "2026-12-22" },
  total: 10,
  by_status: [
    { status: "APPROVED", count: 6 },
    { status: "REJECTED", count: 2 },
    { status: "CANCELLED", count: 2 },
  ],
  rates: {
    approval_rate_pct: 60.0,
    rejection_rate_pct: 20.0,
    cancellation_rate_pct: 20.0,
  },
  avg_decision_hours: 3.2,
  decision_sample_count: 8,
  catalogue: { active_services: 13, inactive_services: 1 },
  top_services: [
    { service_id: 1, name: "Seminar Hall", category: "VENUE", request_count: 6 },
  ],
  by_category: [{ category: "VENUE", request_count: 6 }],
  by_department: [{ department_id: 1, code: "CSE", name: "Computer Science", count: 10 }],
  trends: [{ date: "2026-12-10", count: 6 }],
};

const sampleModules: ModuleAnalyticsResponse = {
  date_range: { date_from: "2026-12-01", date_to: "2026-12-22" },
  resource_exchange: {
    total_listings: 14,
    by_preference: [{ preference: "LEND", count: 10 }],
    by_listing_status: [{ status: "AVAILABLE", count: 14 }],
    total_requests: 9,
    by_request_status: [
      { status: "RETURNED", count: 5 },
      { status: "COMPLETED", count: 4 },
    ],
    reports_by_status: [],
    open_reports: 0,
  },
  academic_resources: {
    total_uploads: 19,
    active_uploads: 17,
    removed_uploads: 2,
    verified_count: 11,
    unverified_active_count: 6,
    verification_rate_pct: 57.9,
    by_type: [{ resource_type: "NOTES", count: 12 }],
    by_extension: [{ extension: ".pdf", count: 14 }],
    all_time_downloads: 342,
    downloads_scope: "ALL_TIME",
    total_storage_bytes: 5242880,
    reports_by_status: [],
    open_reports: 1,
  },
  lost_found: {
    total_items: 6,
    by_type: [
      { report_type: "LOST", count: 4 },
      { report_type: "FOUND", count: 2 },
    ],
    by_status: [{ status: "RESOLVED", count: 3 }],
    by_category: [{ category: "ID_CARD", count: 3 }],
    resolved_count: 3,
    resolution_rate_pct: 50.0,
    avg_resolution_hours: 12.0,
    resolution_sample_count: 3,
    total_claims: 4,
    claims_by_status: [{ status: "VERIFIED", count: 2 }],
    suspicious_claims_count: 1,
  },
  ride_sharing: {
    total_rides: 5,
    by_status: [{ status: "ACTIVE", count: 4 }],
    total_seats: 16,
    seats_booked: 12,
    seat_utilization_pct: 75.0,
    verified_routes_count: 4,
    verified_routes_pct: 80.0,
    total_requests: 12,
    requests_by_status: [{ status: "APPROVED", count: 12 }],
  },
  bulletins: {
    total: 6,
    by_type: [
      { content_type: "NOTICE", count: 4 },
      { content_type: "EVENT", count: 2 },
    ],
    by_status: [{ status: "PUBLISHED", count: 6 }],
    by_category: [{ category: "ACADEMIC", count: 4 }],
    pinned_notices: 2,
    recorded_reads: 45,
    unique_readers: 30,
  },
  notifications: {
    total: 80,
    read: 60,
    unread: 20,
    read_rate_pct: 75.0,
    avg_read_hours: 1.5,
    by_category: [
      { category: "REPUTATION", read: 30, unread: 10, total: 40, read_rate_pct: 75.0 },
    ],
  },
  reputation: {
    total_events: 22,
    awarded_events: 20,
    revoked_events: 2,
    total_awarded_points: 210,
    contributing_students_count: 15,
    by_module: [{ module: "ACADEMIC_RESOURCES", events: 10, points: 200 }],
    by_rule: [{ rule_code: "ACADEMIC_RESOURCE_VERIFIED", events: 10, points: 200 }],
    active_badges_count: 8,
    badge_history_by_action: [{ action: "EARNED", count: 8 }],
  },
};

const emptyOverview: OverviewAnalyticsResponse = {
  date_range: { date_from: null, date_to: null },
  users: {
    active_students: 0,
    active_faculty: 0,
    active_hods: 0,
    active_admins: 1,
    active_total: 1,
    inactive_total: 0,
    active_departments: 0,
    total_departments: 0,
  },
  queues: {
    pending_complaints: 0,
    pending_service_requests: 0,
    active_resource_listings: 0,
    open_lost_found: 0,
    active_bulletins: 0,
  },
  academic_resources: {
    uploads_in_range: 0,
    active_uploads: 0,
    all_time_downloads: 0,
    downloads_scope: "ALL_TIME",
  },
  notifications: { total: 0, read: 0, unread: 0, read_rate_pct: 0 },
  activity_trends: [],
};

const emptyDepartments: DepartmentAnalyticsResponse = {
  date_range: { date_from: null, date_to: null },
  include_inactive: false,
  totals: {
    departments: 0,
    active_students: 0,
    active_faculty: 0,
    active_hods: 0,
    complaints: 0,
    service_requests: 0,
    academic_resources: 0,
  },
  departments: [],
};

const emptyComplaints: ComplaintAnalyticsResponse = {
  date_range: { date_from: null, date_to: null },
  total: 0,
  resolved_count: 0,
  open_count: 0,
  reopened_count: 0,
  unassigned_count: 0,
  resolution_rate_pct: 0,
  avg_resolution_hours: null,
  resolution_sample_count: 0,
  by_category: [],
  by_status: [],
  by_department: [],
  trends: [],
};

const emptyServices: ServiceAnalyticsResponse = {
  date_range: { date_from: null, date_to: null },
  total: 0,
  by_status: [],
  rates: { approval_rate_pct: 0, rejection_rate_pct: 0, cancellation_rate_pct: 0 },
  avg_decision_hours: null,
  decision_sample_count: 0,
  catalogue: { active_services: 0, inactive_services: 0 },
  top_services: [],
  by_category: [],
  by_department: [],
  trends: [],
};

const emptyModules: ModuleAnalyticsResponse = {
  date_range: { date_from: null, date_to: null },
  resource_exchange: {
    total_listings: 0,
    by_preference: [],
    by_listing_status: [],
    total_requests: 0,
    by_request_status: [],
    reports_by_status: [],
    open_reports: 0,
  },
  academic_resources: {
    total_uploads: 0,
    active_uploads: 0,
    removed_uploads: 0,
    verified_count: 0,
    unverified_active_count: 0,
    verification_rate_pct: 0,
    by_type: [],
    by_extension: [],
    all_time_downloads: 0,
    downloads_scope: "ALL_TIME",
    total_storage_bytes: 0,
    reports_by_status: [],
    open_reports: 0,
  },
  lost_found: {
    total_items: 0,
    by_type: [],
    by_status: [],
    by_category: [],
    resolved_count: 0,
    resolution_rate_pct: 0,
    avg_resolution_hours: null,
    resolution_sample_count: 0,
    total_claims: 0,
    claims_by_status: [],
    suspicious_claims_count: 0,
  },
  ride_sharing: {
    total_rides: 0,
    by_status: [],
    total_seats: 0,
    seats_booked: 0,
    seat_utilization_pct: 0,
    verified_routes_count: 0,
    verified_routes_pct: 0,
    total_requests: 0,
    requests_by_status: [],
  },
  bulletins: {
    total: 0,
    by_type: [],
    by_status: [],
    by_category: [],
    pinned_notices: 0,
    recorded_reads: 0,
    unique_readers: 0,
  },
  notifications: {
    total: 0,
    read: 0,
    unread: 0,
    read_rate_pct: 0,
    avg_read_hours: null,
    by_category: [],
  },
  reputation: {
    total_events: 0,
    awarded_events: 0,
    revoked_events: 0,
    total_awarded_points: 0,
    contributing_students_count: 0,
    by_module: [],
    by_rule: [],
    active_badges_count: 0,
    badge_history_by_action: [],
  },
};

function renderAnalyticsPage(user: AuthUser = adminUser) {
  vi.spyOn(AuthContextModule, "useAuth").mockReturnValue({
    user,
    isLoading: false,
    login: vi.fn(),
    changePassword: vi.fn(),
    logout: vi.fn(),
  });
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <MemoryRouter initialEntries={["/admin/analytics"]}>
          <Routes>
            <Route path="/" element={<div>Home Redirect</div>} />
            <Route
              path="/admin/analytics"
              element={
                <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                  <AdminAnalyticsPage />
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("AdminAnalyticsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("blocks non-administrators from accessing /admin/analytics", () => {
    renderAnalyticsPage(studentUser);
    expect(screen.getByText("Home Redirect")).toBeInTheDocument();
  });

  it("renders loading state, then all five sections with scope labels and no rankings", async () => {
    vi.spyOn(analyticsService, "fetchAnalyticsOverview").mockResolvedValue(sampleOverview);
    vi.spyOn(analyticsService, "fetchAnalyticsDepartments").mockResolvedValue(sampleDepartments);
    vi.spyOn(analyticsService, "fetchAnalyticsComplaints").mockResolvedValue(sampleComplaints);
    vi.spyOn(analyticsService, "fetchAnalyticsServices").mockResolvedValue(sampleServices);
    vi.spyOn(analyticsService, "fetchAnalyticsModules").mockResolvedValue(sampleModules);

    renderAnalyticsPage();
    expect(screen.getByText(/Loading campus analytics/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("Overview")).toBeInTheDocument();
      expect(screen.getByText("Department Analytics")).toBeInTheDocument();
      expect(screen.getByText("Complaint Analytics")).toBeInTheDocument();
      expect(screen.getByText("Campus Service Booking")).toBeInTheDocument();
      expect(screen.getByText("Module Analytics")).toBeInTheDocument();
    });

    expect(screen.getByText("342")).toBeInTheDocument();
    expect(screen.getByText("5.0 MB")).toBeInTheDocument();
    expect(screen.getByText("Seminar Hall")).toBeInTheDocument();
    expect(screen.getAllByText(/All-time Downloads/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/All-time Storage/i)).toBeInTheDocument();
    expect(screen.getByText(/6.5 hrs/i)).toBeInTheDocument();
    expect(screen.getByText(/3.2 hrs/i)).toBeInTheDocument();
    expect(screen.getByText(/of all uploads in period \(active \+ removed\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Aggregate data only — no individual student rankings or leaderboards/i)).toBeInTheDocument();
    expect(screen.queryByText(/Aarav Student/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/student@campus.edu/i)).not.toBeInTheDocument();
  });

  it("handles empty analytics responses and zero values gracefully", async () => {
    vi.spyOn(analyticsService, "fetchAnalyticsOverview").mockResolvedValue(emptyOverview);
    vi.spyOn(analyticsService, "fetchAnalyticsDepartments").mockResolvedValue(emptyDepartments);
    vi.spyOn(analyticsService, "fetchAnalyticsComplaints").mockResolvedValue(emptyComplaints);
    vi.spyOn(analyticsService, "fetchAnalyticsServices").mockResolvedValue(emptyServices);
    vi.spyOn(analyticsService, "fetchAnalyticsModules").mockResolvedValue(emptyModules);

    renderAnalyticsPage();

    await waitFor(() => {
      expect(
        screen.getAllByText(/No activity recorded in this date range/i).length
      ).toBeGreaterThanOrEqual(3);
      expect(screen.getByText(/No departments match the current filter/i)).toBeInTheDocument();
      expect(screen.getByText(/No service requests recorded in this period/i)).toBeInTheDocument();
    });
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(2);
  });

  it("shows error state and retries when Refresh or Retry is clicked", async () => {
    const ovSpy = vi
      .spyOn(analyticsService, "fetchAnalyticsOverview")
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce(sampleOverview);
    vi.spyOn(analyticsService, "fetchAnalyticsDepartments").mockResolvedValue(sampleDepartments);
    vi.spyOn(analyticsService, "fetchAnalyticsComplaints").mockResolvedValue(sampleComplaints);
    vi.spyOn(analyticsService, "fetchAnalyticsServices").mockResolvedValue(sampleServices);
    vi.spyOn(analyticsService, "fetchAnalyticsModules").mockResolvedValue(sampleModules);

    renderAnalyticsPage();

    const retryBtn = await screen.findByRole("button", { name: "Retry" });
    fireEvent.click(retryBtn);

    await waitFor(() => {
      expect(ovSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText("Overview")).toBeInTheDocument();
    });
  });

  it("supports date presets, custom range validation, and consistent refresh across all 5 endpoints", async () => {
    const ovSpy = vi.spyOn(analyticsService, "fetchAnalyticsOverview").mockResolvedValue(sampleOverview);
    const deptSpy = vi.spyOn(analyticsService, "fetchAnalyticsDepartments").mockResolvedValue(sampleDepartments);
    const compSpy = vi.spyOn(analyticsService, "fetchAnalyticsComplaints").mockResolvedValue(sampleComplaints);
    const svcSpy = vi.spyOn(analyticsService, "fetchAnalyticsServices").mockResolvedValue(sampleServices);
    const modSpy = vi.spyOn(analyticsService, "fetchAnalyticsModules").mockResolvedValue(sampleModules);

    renderAnalyticsPage();
    await waitFor(() => expect(ovSpy).toHaveBeenCalledTimes(1));

    // All time preset clears date_from and date_to for all 5 endpoints
    fireEvent.click(screen.getByRole("button", { name: "All time" }));
    await waitFor(() => {
      expect(ovSpy).toHaveBeenLastCalledWith({ date_from: undefined, date_to: undefined });
      expect(deptSpy).toHaveBeenLastCalledWith({
        date_from: undefined,
        date_to: undefined,
        include_inactive: false,
      });
      expect(compSpy).toHaveBeenLastCalledWith({ date_from: undefined, date_to: undefined });
      expect(svcSpy).toHaveBeenLastCalledWith({ date_from: undefined, date_to: undefined });
      expect(modSpy).toHaveBeenLastCalledWith({ date_from: undefined, date_to: undefined });
    });

    // Valid custom range applies consistently
    fireEvent.change(screen.getByLabelText("Date from"), { target: { value: "2026-12-01" } });
    fireEvent.change(screen.getByLabelText("Date to"), { target: { value: "2026-12-15" } });
    await waitFor(() => {
      expect(ovSpy).toHaveBeenLastCalledWith({ date_from: "2026-12-01", date_to: "2026-12-15" });
      expect(compSpy).toHaveBeenLastCalledWith({ date_from: "2026-12-01", date_to: "2026-12-15" });
      expect(svcSpy).toHaveBeenLastCalledWith({ date_from: "2026-12-01", date_to: "2026-12-15" });
      expect(modSpy).toHaveBeenLastCalledWith({ date_from: "2026-12-01", date_to: "2026-12-15" });
    });

    // Reversed custom date range shows validation error instead of firing API calls
    const prevCalls = ovSpy.mock.calls.length;
    fireEvent.change(screen.getByLabelText("Date from"), { target: { value: "2026-12-20" } });
    expect(screen.getByText(/Start date cannot be after end date/i)).toBeInTheDocument();
    expect(ovSpy).toHaveBeenCalledTimes(prevCalls);

    // Fix date range and trigger Refresh across all 5 endpoints
    fireEvent.change(screen.getByLabelText("Date from"), { target: { value: "2026-12-01" } });
    await waitFor(() => expect(ovSpy.mock.calls.length).toBeGreaterThanOrEqual(prevCalls));
    const beforeRefresh = ovSpy.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() => expect(ovSpy.mock.calls.length).toBeGreaterThan(beforeRefresh));
  });
});
