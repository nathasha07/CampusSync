import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as bulletinService from "../services/bulletinService";
import { CampusBulletinPage } from "./CampusBulletinPage";

describe("CampusBulletinPage", () => {
  it("renders unified Notices and Events tabs and external Google Forms register button", async () => {
    vi.spyOn(bulletinService, "listBulletins").mockResolvedValueOnce([
      {
        id: 1,
        content_type: "EVENT",
        title: "Annual Hackathon",
        description: "Open to all departments",
        category: "HACKATHON",
        author_id: 2,
        author_name: "Dr. Rajesh",
        author_role: "FACULTY",
        department: null,
        target_audience: "ALL",
        published_at: "2026-12-21T08:00:00Z",
        expires_at: "2026-12-30T23:59:00Z",
        status: "PUBLISHED",
        moderation_note: null,
        is_read: false,
        created_at: null,
        event: {
          organizer: "Tech Club",
          venue: "Main Auditorium",
          start_at: "2026-12-28T09:00:00Z",
          end_at: "2026-12-28T17:00:00Z",
          registration_url: "https://forms.gle/testForm123",
          registration_deadline: null,
          poster_url: null,
        },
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
              <CampusBulletinPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(screen.getByRole("button", { name: "All" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Notices" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Events" })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/Annual Hackathon/i)).toBeInTheDocument();
      const link = screen.getByRole("link", { name: /Register \(Google Forms\)/i });
      expect(link).toHaveAttribute("href", "https://forms.gle/testForm123");
    });
  });
});
