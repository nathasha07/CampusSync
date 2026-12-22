import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as AuthContextModule from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as adminService from "../services/adminService";
import * as academicResourceService from "../services/academicResourceService";
import type { AuthUser } from "../types/auth";
import type { AcademicResource } from "../types/academicResource";
import { AcademicResourcesPage } from "./AcademicResourcesPage";

const mockResource: AcademicResource = {
  id: 101,
  uploader_id: 2,
  uploader_name: "Aarav Student",
  uploader_role: "STUDENT",
  uploader_designation: null,
  uploader_department: "CSE",
  department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
  semester: 4,
  subject_code: "CS401",
  subject_name: "Operating Systems",
  title: "Deadlocks Lecture Notes",
  description: "Banker's algorithm and resource allocation graphs.",
  resource_type: "NOTES",
  original_filename: "deadlocks.pdf",
  file_extension: ".pdf",
  file_size_bytes: 204800,
  mime_type: "application/pdf",
  download_url: "/api/v1/academic-resources/101/download",
  can_preview_pdf: true,
  download_count: 7,
  status: "ACTIVE",
  is_verified: false,
  verified_at: null,
  verification_note: null,
  moderation_note: null,
  moderated_at: null,
  created_at: "2026-12-21T10:00:00Z",
  updated_at: "2026-12-21T10:00:00Z",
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
          <AcademicResourcesPage />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("AcademicResourcesPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(adminService, "listDepartments").mockResolvedValue([
      { id: 1, code: "CSE", name: "Computer Science", is_active: true },
    ]);
    vi.spyOn(academicResourceService, "listAcademicSubjects").mockResolvedValue([
      { subject_name: "Operating Systems", subject_code: "CS401", resource_count: 1 },
    ]);
    vi.spyOn(academicResourceService, "listAcademicResources").mockResolvedValue([mockResource]);
  });

  it("renders library items, subject grouping, and hides moderation queue from HOD", async () => {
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
      expect(screen.getByText(/Deadlocks Lecture Notes/i)).toBeInTheDocument();
      expect(screen.getByText(/Downloads: 7/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Upload Resource/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Preview PDF/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Report/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Moderation Queue/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Group by Subject/i }));
    expect(
      screen.getByRole("heading", { name: /CS401 — Operating Systems \(1\)/i })
    ).toBeInTheDocument();
  });

  it("shows Moderation Queue for administrators and opens review modal", async () => {
    vi.spyOn(academicResourceService, "listAcademicResourceReports").mockResolvedValue([
      {
        id: 9,
        academic_resource_id: 101,
        resource_title: "Deadlocks Lecture Notes",
        resource_status: "ACTIVE",
        resource_subject: "Operating Systems",
        reporter_id: 4,
        reporter_name: "Prof. Meera",
        reason: "Outdated syllabus version",
        status: "OPEN",
        resolution_note: null,
        reviewed_by_name: null,
        reviewed_at: null,
        created_at: "2026-12-21T11:00:00Z",
      },
    ]);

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
      expect(screen.getByRole("button", { name: /Moderation Queue/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Moderation Queue/i }));
    await waitFor(() => {
      expect(screen.getByText(/Outdated syllabus version/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Review Report/i })).toBeInTheDocument();
  });

  it("displays Pending Verification pill, hides Verify from HOD, and allows Admin to verify", async () => {
    const verifySpy = vi
      .spyOn(academicResourceService, "verifyAcademicResource")
      .mockResolvedValue({
        resource: {
          ...mockResource,
          is_verified: true,
          verified_at: "2026-12-22T10:00:00Z",
          verification_note: "Syllabus match confirmed",
        },
        reputation_awarded: true,
      });

    // Non-admin (HOD) sees Pending Verification but NO Verify button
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
      expect(screen.getByText(/Pending Verification/i)).toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: /^Verify$/i })).not.toBeInTheDocument();

    // Admin sees Verify button and submits modal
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
      expect(screen.getByRole("button", { name: /^Verify$/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /^Verify$/i }));
    fireEvent.change(screen.getByLabelText(/Optional Verification Note/i), {
      target: { value: "Syllabus match confirmed" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Confirm Verify/i }));

    await waitFor(() => {
      expect(verifySpy).toHaveBeenCalledWith(101, "Syllabus match confirmed");
      expect(
        screen.getByText(/Resource verified and reputation points awarded/i)
      ).toBeInTheDocument();
    });
  });
});
