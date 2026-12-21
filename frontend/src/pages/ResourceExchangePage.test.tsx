import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as resourceService from "../services/resourceService";
import { ResourceExchangePage } from "./ResourceExchangePage";

describe("ResourceExchangePage", () => {
  it("renders campus resource listings and search controls", async () => {
    vi.spyOn(resourceService, "listResources").mockResolvedValueOnce([
      {
        id: 1,
        owner_id: 99,
        owner_name: "Priya",
        owner_department: "CSE",
        title: "Engineering Mathematics Textbook",
        description: "Clean condition, semester 3",
        category: "BOOKS",
        condition: "GOOD",
        preference: "LEND",
        status: "AVAILABLE",
        pickup_location: "Main Library",
        image_url: null,
        moderation_note: null,
        created_at: null,
        updated_at: null,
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
              <ResourceExchangePage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Engineering Mathematics Textbook/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Request Item/i })).toBeInTheDocument();
    });
  });
});
