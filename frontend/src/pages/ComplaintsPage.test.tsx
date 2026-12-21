import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as complaintService from "../services/complaintService";
import { ComplaintsPage } from "./ComplaintsPage";

describe("ComplaintsPage", () => {
  it("renders submitted complaints with status and category", async () => {
    vi.spyOn(complaintService, "listComplaints").mockResolvedValueOnce([
      {
        id: 1,
        reporter_id: 2,
        reporter_name: "Aarav",
        reporter_role: "STUDENT",
        title: "WiFi drops in Lab 3",
        description: "Frequent disconnects during afternoon labs.",
        category: "INTERNET_IT",
        location_hint: "CSE Lab 3",
        attachment_url: null,
        status: "ASSIGNED",
        assigned_department: { id: 1, code: "CSE", name: "Computer Science", is_active: true },
        assigned_to_user_id: 5,
        assigned_to_name: "IT Support",
        staff_response: null,
        resolution_remarks: null,
        resolved_at: null,
        created_at: "2026-12-21T10:00:00Z",
        updated_at: null,
        history: [],
      },
    ]);

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter>
              <ComplaintsPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/WiFi drops in Lab 3/i)).toBeInTheDocument();
      expect(screen.getByText(/IT Support/i)).toBeInTheDocument();
    });
  });
});
