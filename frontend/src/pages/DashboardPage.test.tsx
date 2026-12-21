import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as dashboardService from "../services/dashboardService";
import { DashboardPage } from "./DashboardPage";

describe("DashboardPage", () => {
  it("renders HOD service request summary when backend returns HOD faculty dashboard", async () => {
    vi.spyOn(dashboardService, "fetchDashboardSummary").mockResolvedValueOnce({
      role: "FACULTY",
      designation: "HOD",
      unread_notifications: 0,
      summary: {
        is_hod: true,
        department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
        department_student_count: 120,
        published_notices: 0,
        published_events: 0,
        active_rides: 0,
        hod_service_requests: { pending: 0, approved: 0, rejected: 0 },
      },
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter>
              <DashboardPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Department Service Request Approvals/i)).toBeInTheDocument();
      expect(screen.getByText("120")).toBeInTheDocument();
    });
  });

  it("renders admin KPI counts and department statistics for ADMINISTRATOR", async () => {
    vi.spyOn(dashboardService, "fetchDashboardSummary").mockResolvedValueOnce({
      role: "ADMINISTRATOR",
      designation: null,
      unread_notifications: 0,
      summary: {
        counts: {
          total_students: 45,
          total_faculty: 8,
          total_hods: 2,
          total_admins: 1,
          total_departments: 3,
        },
        department_stats: [
          {
            id: 1,
            code: "CSE",
            name: "Computer Science and Engineering",
            student_count: 30,
            faculty_count: 5,
          },
        ],
        recent_imports: [],
        module_queues: {
          pending_complaints: 0,
          pending_service_requests: 0,
          active_resource_listings: 0,
          open_lost_found: 0,
          active_bulletins: 0,
        },
      },
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter>
              <DashboardPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("45")).toBeInTheDocument();
      expect(screen.getByText(/Computer Science and Engineering/i)).toBeInTheDocument();
    });
  });
});
