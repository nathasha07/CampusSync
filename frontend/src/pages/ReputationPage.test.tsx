import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as AuthContextModule from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as reputationService from "../services/reputationService";
import type { AuthUser } from "../types/auth";
import { ReputationPage } from "./ReputationPage";

const studentUser: AuthUser = {
  id: 2,
  email: "student@campus.edu",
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
};

function renderPage(user: AuthUser = studentUser) {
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
          <ReputationPage />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("ReputationPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders summary, milestone progress, module breakdown, and badge states without leaderboard", async () => {
    vi.spyOn(reputationService, "fetchMyReputationSummary").mockResolvedValue({
      eligible: true,
      total_points: 45,
      qualifying_modules: ["RESOURCE_EXCHANGE", "LOST_FOUND"],
      active_badge_count: 1,
      next_milestone: {
        code: "ACTIVE_CONTRIBUTOR",
        name: "Active Contributor",
        threshold: 75,
        remaining_points: 30,
      },
      module_breakdown: {
        RESOURCE_EXCHANGE: 10,
        LOST_FOUND: 15,
        ACADEMIC_RESOURCES: 0,
        ADMIN: 20,
      },
    });
    vi.spyOn(reputationService, "fetchMyBadges").mockResolvedValue({
      eligible: true,
      active_badge_count: 1,
      badges: [
        {
          badge: {
            code: "GETTING_STARTED",
            name: "Getting Started",
            description: "Reach 25 reputation points.",
            icon_key: "sparkles",
            category: "MILESTONE",
            criteria_type: "TOTAL_POINTS",
            criteria_rule_code: null,
            threshold: 25,
            sort_order: 10,
          },
          is_earned: true,
          ever_earned: true,
          first_awarded_at: "2026-12-10T10:00:00Z",
          last_awarded_at: "2026-12-10T10:00:00Z",
          last_revoked_at: null,
          current_progress: 25,
          target_progress: 25,
        },
        {
          badge: {
            code: "LENDING_HAND",
            name: "Lending Hand",
            description: "Complete 3 LEND transactions.",
            icon_key: "hand-helping",
            category: "CONTRIBUTION",
            criteria_type: "RULE_COUNT",
            criteria_rule_code: "RESOURCE_LEND_OWNER",
            threshold: 3,
            sort_order: 50,
          },
          is_earned: false,
          ever_earned: true,
          first_awarded_at: "2026-12-01T10:00:00Z",
          last_awarded_at: "2026-12-01T10:00:00Z",
          last_revoked_at: "2026-12-05T10:00:00Z",
          current_progress: 2,
          target_progress: 3,
        },
        {
          badge: {
            code: "ALL_ROUNDER",
            name: "All-Rounder",
            description: "Contribute across all 3 core modules.",
            icon_key: "award",
            category: "CONTRIBUTION",
            criteria_type: "ALL_MODULES",
            criteria_rule_code: null,
            threshold: 1,
            sort_order: 90,
          },
          is_earned: false,
          ever_earned: false,
          first_awarded_at: null,
          last_awarded_at: null,
          last_revoked_at: null,
          current_progress: 2,
          target_progress: 3,
        },
      ],
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("45")).toBeInTheDocument();
      expect(screen.getByText(/Next Milestone: Active Contributor \(75 pts\)/i)).toBeInTheDocument();
      expect(screen.getByText(/30 pts to go/i)).toBeInTheDocument();
      expect(screen.getByText("Getting Started")).toBeInTheDocument();
      expect(screen.getByText("Lending Hand")).toBeInTheDocument();
      expect(screen.getByText("All-Rounder")).toBeInTheDocument();
    });
    expect(screen.getByText(/Qualifying Modules \(2\/3\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Previously earned .* • Revoked/i)).toBeInTheDocument();
    expect(screen.queryByText(/leaderboard/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/top students/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/ranking/i)).not.toBeInTheDocument();
  });

  it("loads contribution history, badge history, and dynamic rules tab", async () => {
    vi.spyOn(reputationService, "fetchMyReputationSummary").mockResolvedValue({
      eligible: true,
      total_points: 20,
      qualifying_modules: ["ACADEMIC_RESOURCES"],
      active_badge_count: 0,
      next_milestone: {
        code: "GETTING_STARTED",
        name: "Getting Started",
        threshold: 25,
        remaining_points: 5,
      },
      module_breakdown: {
        RESOURCE_EXCHANGE: 0,
        LOST_FOUND: 0,
        ACADEMIC_RESOURCES: 20,
        ADMIN: 0,
      },
    });
    vi.spyOn(reputationService, "fetchMyBadges").mockResolvedValue({
      eligible: true,
      active_badge_count: 0,
      badges: [],
    });
    const contribSpy = vi.spyOn(reputationService, "fetchMyContributions").mockResolvedValue({
      eligible: true,
      contributions: [
        {
          id: 1,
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
        },
      ],
      pagination: { page: 1, per_page: 10, total: 15, pages: 2 },
    });
    vi.spyOn(reputationService, "fetchMyBadgeHistory").mockResolvedValue({
      eligible: true,
      history: [
        {
          id: 7,
          user_badge_id: 3,
          user_id: 2,
          badge_id: 1,
          badge_code: "GETTING_STARTED",
          badge_name: "Getting Started",
          action: "REVOKED",
          reason: "Award revoked",
          source_event_id: 1,
          created_at: "2026-12-21T10:00:00Z",
        },
      ],
      pagination: { page: 1, per_page: 10, total: 1, pages: 1 },
    });
    vi.spyOn(reputationService, "fetchReputationRules").mockResolvedValue({
      rules: [
        {
          code: "RESOURCE_LEND_OWNER",
          module: "RESOURCE_EXCHANGE",
          name: "Lent Resource Returned",
          description: "Owner confirmed return.",
          points: 10,
          min_points: null,
          max_points: null,
          cooldown_days: 30,
        },
      ],
      badges: [],
      policy: {
        eligible_role: "STUDENT",
        resource_exchange_cooldown_days: 30,
        cooldown_scope: "Symmetric across all Resource Exchange types.",
        manual_award_counts_toward_milestones: true,
        manual_award_counts_toward_all_rounder: false,
      },
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Contribution History/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Contribution History/i }));
    await waitFor(() => {
      expect(screen.getByText("Verified OS Notes")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    await waitFor(() => {
      expect(contribSpy).toHaveBeenCalledWith(expect.objectContaining({ page: 2 }));
    });

    fireEvent.click(screen.getByRole("button", { name: /Badge History/i }));
    await waitFor(() => {
      expect(screen.getByText("REVOKED")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /How Points Work/i }));
    await waitFor(() => {
      expect(screen.getByText(/30-Day Resource Exchange Cooldown/i)).toBeInTheDocument();
      expect(screen.getByText("Lent Resource Returned")).toBeInTheDocument();
      expect(screen.getByText("+10")).toBeInTheDocument();
    });
  });

  it("shows student-only info banner for non-students and shows error state with retry", async () => {
    vi.spyOn(reputationService, "fetchMyReputationSummary").mockRejectedValueOnce(
      new Error("Server down")
    );
    renderPage();
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/Server down/i);
    });

    vi.restoreAllMocks();
    vi.spyOn(reputationService, "fetchMyReputationSummary").mockResolvedValue({
      eligible: false,
      total_points: 0,
      qualifying_modules: [],
      active_badge_count: 0,
      next_milestone: null,
      module_breakdown: {
        RESOURCE_EXCHANGE: 0,
        LOST_FOUND: 0,
        ACADEMIC_RESOURCES: 0,
        ADMIN: 0,
      },
    });
    vi.spyOn(reputationService, "fetchReputationRules").mockResolvedValue({
      rules: [],
      badges: [],
      policy: {
        eligible_role: "STUDENT",
        resource_exchange_cooldown_days: 30,
        cooldown_scope: "Symmetric cooldown.",
        manual_award_counts_toward_milestones: true,
        manual_award_counts_toward_all_rounder: false,
      },
    });

    renderPage({
      ...studentUser,
      role: "FACULTY",
      designation: "HOD",
      student_id: null,
      faculty_id: "FAC1002",
    });
    await waitFor(() => {
      expect(screen.getByText(/Student-Only Reputation Program/i)).toBeInTheDocument();
    });
  });
});
