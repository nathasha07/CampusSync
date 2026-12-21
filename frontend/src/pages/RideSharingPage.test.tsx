import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as rideService from "../services/rideService";
import { RideSharingPage } from "./RideSharingPage";

vi.mock("../components/RideMap", () => ({
  RideMap: () => <div data-testid="mock-ride-map" />,
}));

describe("RideSharingPage", () => {
  it("renders upcoming rides with verified route distance and duration", async () => {
    vi.spyOn(rideService, "listRides").mockResolvedValueOnce([
      {
        id: 1,
        owner_id: 99,
        owner_name: "Priya",
        owner_department: "CSE",
        owner_role: "FACULTY",
        pickup_name: "Town Bus Stand",
        pickup_lat: 11.25,
        pickup_lng: 75.78,
        destination_name: "Campus Gate",
        destination_lat: 11.29,
        destination_lng: 75.81,
        departure_date: "2026-12-22",
        departure_time: "08:30",
        vehicle_details: "Silver Swift",
        total_seats: 3,
        available_seats: 2,
        notes: null,
        route_distance_km: 12.4,
        route_duration_min: 22,
        route_geometry: [
          [11.25, 75.78],
          [11.29, 75.81],
        ],
        route_verified: true,
        route_provider: "OSRM",
        status: "ACTIVE",
        moderation_note: null,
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
              <RideSharingPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Town Bus Stand → Campus Gate/i)).toBeInTheDocument();
      expect(screen.getByText(/~12.4 km • ~22 min/i)).toBeInTheDocument();
    });
  });
});
