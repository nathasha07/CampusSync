import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProtectedRoute } from "../../components/ProtectedRoute";
import * as AuthContextModule from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import * as adminService from "../../services/adminService";
import * as reputationService from "../../services/reputationService";
import type { AuthUser } from "../../types/auth";
import { AdminReputationPage } from "./AdminReputationPage";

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

const sampleStudent: AuthUser = {
  ...adminUser,
  id: 2,
  email: "student1@campus.edu",
  role: "STUDENT",
  full_name: "Aarav Student",
  student_id: "CS2024001",
  department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
};

function renderAdminPage(user: AuthUser = adminUser) {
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
        <MemoryRouter initialEntries={["/admin/reputation"]}>
          <Routes>
            <Route path="/" element={<div>Home Redirect</div>} />
            <Route
              path="/admin/reputation"
              element={
                <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                  <AdminReputationPage />
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("AdminReputationPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(reputationService, "fetchReputationRules").mockResolvedValue({
      rules: [
        {
          code: "ADMIN_MANUAL_AWARD",
          module: "ADMIN",
          name: "Administrator Manual Award",
          description: "Manual positive award.",
          points: 0,
          min_points: 5,
          max_points: 50,
          cooldown_days: null,
        },
      ],
      badges: [],
      policy: {
        eligible_role: "STUDENT",
        resource_exchange_cooldown_days: 30,
        cooldown_scope: "Symmetric cooldown.",
        manual_award_counts_toward_milestones: true,
        manual_award_counts_toward_all_rounder: false,
      },
    });
    vi.spyOn(reputationService, "fetchAdminContributions").mockResolvedValue({
      contributions: [
        {
          id: 41,
          user_id: 2,
          student_name: "Aarav Student",
          rule_code: "ACADEMIC_RESOURCE_VERIFIED",
          module: "ACADEMIC_RESOURCES",
          points_awarded: 20,
          source_entity_type: "academic_resource",
          source_entity_id: 101,
          summary: "Verified OS Notes",
          status: "AWARDED",
          revocation_reason: null,
          revoked_at: null,
          reinstatement_reason: null,
          reinstated_at: null,
          created_at: "2026-12-20T10:00:00Z",
          counterparty_user_id: null,
          pair_key: null,
          created_by_id: 1,
          revoked_by_id: null,
          revoked_by_name: null,
          reinstated_by_id: null,
          reinstated_by_name: null,
        },
      ],
      pagination: { page: 1, per_page: 20, total: 1, pages: 1 },
    });
  });

  it("blocks non-administrators from accessing /admin/reputation", () => {
    renderAdminPage(sampleStudent);
    expect(screen.getByText("Home Redirect")).toBeInTheDocument();
  });

  it("supports student search, manual award submission, and contribution revocation", async () => {
    vi.spyOn(adminService, "searchAdminUsers").mockResolvedValue({
      users: [sampleStudent],
      pagination: { page: 1, per_page: 20, total: 1, pages: 1 },
    });
    const awardSpy = vi.spyOn(reputationService, "grantManualAward").mockResolvedValue({
      id: 42,
      user_id: 2,
      student_name: "Aarav Student",
      rule_code: "ADMIN_MANUAL_AWARD",
      module: "ADMIN",
      points_awarded: 25,
      source_entity_type: "admin_manual",
      source_entity_id: null,
      summary: "Orientation helper",
      status: "AWARDED",
      revocation_reason: null,
      revoked_at: null,
      reinstatement_reason: null,
      reinstated_at: null,
      created_at: "2026-12-22T10:00:00Z",
      counterparty_user_id: null,
      pair_key: null,
      created_by_id: 1,
      revoked_by_id: null,
      revoked_by_name: null,
      reinstated_by_id: null,
      reinstated_by_name: null,
    });
    const revokeSpy = vi.spyOn(reputationService, "revokeContribution").mockResolvedValue({
      id: 41,
      user_id: 2,
      student_name: "Aarav Student",
      rule_code: "ACADEMIC_RESOURCE_VERIFIED",
      module: "ACADEMIC_RESOURCES",
      points_awarded: 20,
      source_entity_type: "academic_resource",
      source_entity_id: 101,
      summary: "Verified OS Notes",
      status: "REVOKED",
      revocation_reason: "Duplicate upload",
      revoked_at: "2026-12-22T10:05:00Z",
      reinstatement_reason: null,
      reinstated_at: null,
      created_at: "2026-12-20T10:00:00Z",
      counterparty_user_id: null,
      pair_key: null,
      created_by_id: 1,
      revoked_by_id: 1,
      revoked_by_name: "Campus Admin",
      reinstated_by_id: null,
      reinstated_by_name: null,
    });

    renderAdminPage();

    await waitFor(() => {
      expect(screen.getByText("Verified OS Notes")).toBeInTheDocument();
    });

    // Open Manual Award modal, search student, submit valid award
    fireEvent.click(screen.getByRole("button", { name: /Grant Manual Award/i }));
    fireEvent.change(screen.getByPlaceholderText(/Type student name, email, or student ID/i), {
      target: { value: "Aarav" },
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /CS2024001/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /CS2024001/i }));
    fireEvent.change(screen.getByLabelText(/Points/i), { target: { value: "25" } });
    fireEvent.change(screen.getByLabelText(/Summary/i), {
      target: { value: "Orientation helper" },
    });
    fireEvent.change(screen.getByLabelText(/Mandatory Reason/i), {
      target: { value: "Confirmed volunteer hours" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Grant Award$/i }));

    await waitFor(() => {
      expect(awardSpy).toHaveBeenCalledWith({
        user_id: 2,
        points: 25,
        summary: "Orientation helper",
        reason: "Confirmed volunteer hours",
      });
    });

    // Revoke existing award with mandatory reason
    fireEvent.click(screen.getByRole("button", { name: /^Revoke$/i }));
    fireEvent.change(screen.getByLabelText(/Mandatory Reason/i), {
      target: { value: "Duplicate upload" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Confirm Revoke/i }));

    await waitFor(() => {
      expect(revokeSpy).toHaveBeenCalledWith(41, "Duplicate upload");
      expect(screen.getByText(/Contribution #41 is now REVOKED/i)).toBeInTheDocument();
    });
  });

  it("defaults status filter to AWARDED, allows All Statuses, and resets to AWARDED", async () => {
    const fetchSpy = vi.spyOn(reputationService, "fetchAdminContributions");

    renderAdminPage();

    const statusSelect = await screen.findByLabelText("Filter ledger by status");
    expect(statusSelect).toHaveValue("AWARDED");
    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.objectContaining({ status: "AWARDED", page: 1 })
      );
    });

    // All Statuses option remains available for viewing revoked/reinstated history
    fireEvent.change(statusSelect, { target: { value: "" } });
    await waitFor(() => {
      expect(statusSelect).toHaveValue("");
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.objectContaining({ status: "", page: 1 })
      );
    });

    // Switch to REVOKED then reset back to default AWARDED
    fireEvent.change(statusSelect, { target: { value: "REVOKED" } });
    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.objectContaining({ status: "REVOKED", page: 1 })
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Reset Filters" }));
    await waitFor(() => {
      expect(statusSelect).toHaveValue("AWARDED");
      expect(fetchSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ status: "AWARDED", page: 1 })
      );
    });
  });
});
