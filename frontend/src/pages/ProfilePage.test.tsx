import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as dashboardService from "../services/dashboardService";
import { ProfilePage } from "./ProfilePage";

describe("ProfilePage", () => {
  it("renders read-only institutional metadata and editable personal fields", async () => {
    vi.spyOn(dashboardService, "fetchMyProfile").mockResolvedValueOnce({
      id: 1,
      email: "aravind@campus.edu",
      role: "STUDENT",
      designation: null,
      is_active: true,
      must_change_password: false,
      full_name: "Aravind",
      phone: "8908767890",
      department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
      student_id: "TLY23CS001",
      semester: null,
      academic_year: 4,
      admission_year: 2023,
      faculty_id: null,
      last_login_at: null,
      bio: "Final year CS student",
      avatar_url: null,
      password_changed_at: null,
      created_at: null,
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter>
              <ProfilePage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("TLY23CS001")).toBeInTheDocument();
      expect(screen.getByLabelText(/Phone Number/i)).toHaveValue("8908767890");
      expect(screen.getByLabelText(/Bio/i)).toHaveValue("Final year CS student");
    });
  });
});
