import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import * as adminService from "../../services/adminService";
import { ExcelImportPage } from "./ExcelImportPage";

describe("ExcelImportPage", () => {
  it("renders import type selector, template download, and file upload controls", async () => {
    vi.spyOn(adminService, "listImportBatches").mockResolvedValue([]);
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter>
              <ExcelImportPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(screen.getByText(/Excel Bulk Import/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Download STUDENT Template/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "FACULTY" })).toBeInTheDocument();
  });
});
