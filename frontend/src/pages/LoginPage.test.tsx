import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import { LoginPage } from "./LoginPage";

describe("LoginPage", () => {
  it("renders institutional sign-in form without public self-registration", () => {
    render(
      <MemoryRouter>
        <ThemeProvider>
          <AuthProvider>
            <LoginPage />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );

    expect(screen.getByText(/Institutional Sign In/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Institutional Email or ID/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /register|sign up/i })).not.toBeInTheDocument();
  });
});
