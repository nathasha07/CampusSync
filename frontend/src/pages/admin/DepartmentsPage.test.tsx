import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AxiosError } from "axios";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as AuthContextModule from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import * as adminService from "../../services/adminService";
import { DepartmentsPage } from "./DepartmentsPage";

function renderPage() {
  vi.spyOn(AuthContextModule, "useAuth").mockReturnValue({
    user: {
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
    },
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
          <DepartmentsPage />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("DepartmentsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(adminService, "listDepartments").mockResolvedValue([
      { id: 1, code: "ECE", name: "Electronics", is_active: true },
      { id: 2, code: "CSE", name: "cse", is_active: false },
    ]);
  });

  it("shows Delete only for inactive departments and requires confirmation", async () => {
    const deleteSpy = vi
      .spyOn(adminService, "deleteDepartment")
      .mockResolvedValueOnce({ id: 2, code: "CSE", name: "cse", is_active: false });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("ECE")).toBeInTheDocument();
      expect(screen.getByText("CSE")).toBeInTheDocument();
    });

    // Activate & Deactivate buttons are preserved
    expect(screen.getByRole("button", { name: /^Deactivate$/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Activate$/i })).toBeInTheDocument();

    // Only one Delete button exists (for the inactive CSE row)
    const deleteButtons = screen.getAllByRole("button", { name: /^Delete$/i });
    expect(deleteButtons).toHaveLength(1);

    fireEvent.click(deleteButtons[0]);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/Permanently Delete Department\?/i)).toBeInTheDocument();
    expect(deleteSpy).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: /Confirm Delete/i }));
    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith(2);
    });
  });

  it("displays clear error explanation when backend blocks deletion", async () => {
    const blockedErr = new AxiosError("Conflict", "409", undefined, undefined, {
      status: 409,
      statusText: "Conflict",
      headers: {},
      config: {} as never,
      data: {
        error: {
          message:
            "Cannot delete department 'CSE' because it is still linked to: 1 academic resource(s).",
        },
      },
    });
    vi.spyOn(adminService, "deleteDepartment").mockRejectedValueOnce(blockedErr);

    renderPage();
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Delete$/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Delete$/i }));
    fireEvent.click(screen.getByRole("button", { name: /Confirm Delete/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/still linked to: 1 academic resource\(s\)/i)
      ).toBeInTheDocument();
    });
  });
});
