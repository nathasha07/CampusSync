import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as lostFoundService from "../services/lostFoundService";
import { LostFoundPage } from "./LostFoundPage";

describe("LostFoundPage", () => {
  it("renders lost and found reports and claim trigger", async () => {
    vi.spyOn(lostFoundService, "listLostFoundItems").mockResolvedValueOnce([
      {
        id: 1,
        reporter_id: 99,
        reporter_name: "Priya",
        reporter_department: "CSE",
        report_type: "FOUND",
        item_name: "Student ID Card",
        description: "Found near main gate",
        category: "ID_CARD",
        incident_date: "2026-12-18",
        location_hint: "Main Gate",
        verification_prompt: "What is the admission year?",
        image_url: null,
        status: "OPEN",
        moderation_note: null,
        resolved_at: null,
        created_at: null,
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
              <LostFoundPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Student ID Card/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Claim Ownership/i })).toBeInTheDocument();
    });
  });
});
