import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "../context/ThemeContext";
import * as healthService from "../services/healthService";
import { FoundationPage } from "./FoundationPage";

describe("FoundationPage", () => {
  it("renders backend and database status when health check succeeds", async () => {
    vi.spyOn(healthService, "fetchHealthStatus").mockResolvedValueOnce({
      status: "healthy",
      app: "CampusSync",
      version: "v1",
      timestamp: "2026-12-13T00:00:00Z",
      database: {
        connected: true,
        dialect: "mysql",
        error: null,
      },
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <FoundationPage />
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(screen.getByText(/Phase 1 – Project Foundation/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/Connected \(CampusSync v1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Dialect: mysql/i)).toBeInTheDocument();
    });
  });
});
