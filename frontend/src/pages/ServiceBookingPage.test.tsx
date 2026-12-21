import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as AuthContextModule from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as serviceBookingService from "../services/serviceBookingService";
import type { AuthUser } from "../types/auth";
import type { ServiceRequest } from "../types/serviceBooking";
import { ServiceBookingPage } from "./ServiceBookingPage";

const mockRequest: ServiceRequest = {
  id: 42,
  requester_id: 2,
  requester_name: "Aarav Student",
  requester_email: "student1@campus.edu",
  requester_student_id: "CS2024001",
  requester_semester: 4,
  department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
  assigned_hod_user_id: 5,
  assigned_hod_name: "Dr. Rajesh HOD",
  title: "Robotics Seminar 2027",
  organizing_team: "Robotics Club",
  purpose: "Guest lecture on autonomous navigation",
  event_description: "Interactive demo and Q&A session.",
  event_date: "2027-03-10",
  start_time: "10:00",
  end_time: "13:00",
  venue: "CS Seminar Hall",
  additional_requirements: "2 wireless mics",
  services: [
    { id: 1, name: "CS Seminar Hall", category: "VENUE" },
    { id: 2, name: "Projector", category: "EQUIPMENT" },
  ],
  letter_url: "/api/v1/services/files/sample.pdf",
  letter_original_name: "robotics-letter.pdf",
  status: "PENDING",
  decided_by_user_id: null,
  decided_by_name: null,
  decided_at: null,
  rejection_reason: null,
  created_at: "2026-12-21T10:00:00Z",
  updated_at: "2026-12-21T10:00:00Z",
  history: [],
};

function renderWithUser(user: AuthUser) {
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
        <MemoryRouter>
          <ServiceBookingPage />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("ServiceBookingPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(serviceBookingService, "listCatalogue").mockResolvedValue([
      {
        id: 1,
        name: "CS Seminar Hall",
        category: "VENUE",
        description: "Department seminar hall",
        is_active: true,
        created_at: null,
        updated_at: null,
      },
    ]);
  });

  it("renders student request history and rejection reason without HOD actions", async () => {
    vi.spyOn(serviceBookingService, "listServiceRequests").mockResolvedValueOnce([
      {
        ...mockRequest,
        status: "REJECTED",
        rejection_reason: "Hall booked for university exam.",
      },
    ]);

    renderWithUser({
      id: 2,
      email: "student1@campus.edu",
      role: "STUDENT",
      designation: null,
      is_active: true,
      must_change_password: false,
      full_name: "Aarav Student",
      phone: null,
      department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
      student_id: "CS2024001",
      semester: 4,
      academic_year: 2,
      admission_year: 2024,
      gender: null,
      faculty_id: null,
      last_login_at: null,
    });

    await waitFor(() => {
      expect(screen.getByText(/Robotics Seminar 2027/i)).toBeInTheDocument();
      expect(screen.getByText(/Hall booked for university exam/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /New Service Request/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Approve$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Service Catalogue/i })).not.toBeInTheDocument();
  });

  it("allows assigned HOD to review and enforces mandatory rejection reason", async () => {
    vi.spyOn(serviceBookingService, "listServiceRequests").mockResolvedValueOnce([mockRequest]);
    const rejectSpy = vi
      .spyOn(serviceBookingService, "rejectServiceRequest")
      .mockResolvedValueOnce({
        ...mockRequest,
        status: "REJECTED",
        rejection_reason: "Schedule conflict with viva.",
      });

    renderWithUser({
      id: 5,
      email: "hod@campus.edu",
      role: "FACULTY",
      designation: "HOD",
      is_active: true,
      must_change_password: false,
      full_name: "Dr. Rajesh HOD",
      phone: null,
      department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
      student_id: null,
      semester: null,
      academic_year: null,
      admission_year: null,
      gender: null,
      faculty_id: "FAC1002",
      last_login_at: null,
    });

    await waitFor(() => {
      expect(screen.getByText(/Robotics Seminar 2027/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Preview Letter/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Download PDF/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Reject$/i }));
    fireEvent.change(
      screen.getByPlaceholderText(/Explain why this request is rejected/i),
      { target: { value: "Schedule conflict with viva." } }
    );
    fireEvent.click(screen.getByRole("button", { name: /Confirm Rejection/i }));

    await waitFor(() => {
      expect(rejectSpy).toHaveBeenCalledWith(42, "Schedule conflict with viva.");
    });
    expect(screen.queryByRole("button", { name: /Service Catalogue/i })).not.toBeInTheDocument();
  });

  it("renders read-only requests and Service Catalogue tab for Administrators", async () => {
    vi.spyOn(serviceBookingService, "listServiceRequests").mockResolvedValueOnce([mockRequest]);

    renderWithUser({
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
    });

    await waitFor(() => {
      expect(screen.getByText(/Robotics Seminar 2027/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Service Catalogue/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Preview Letter/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Approve$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Reject$/i })).not.toBeInTheDocument();
  });
});
