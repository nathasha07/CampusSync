import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { InteractiveSvgViewer } from "../components/InteractiveSvgViewer";
import { ThemeProvider } from "../context/ThemeContext";
import { CampusMapPage } from "./CampusMapPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: 1,
      email: "student@coet.ac.in",
      full_name: "Test Student",
      role: "STUDENT",
    },
    isLoading: false,
    login: vi.fn(),
    changePassword: vi.fn(),
    logout: vi.fn(),
  }),
}));

vi.mock("../services/notificationService", () => ({
  listNotifications: vi.fn().mockResolvedValue({
    unread_count: 0,
    notifications: [],
    pagination: { page: 1, per_page: 5, total: 0, total_pages: 0 },
    categories: [],
  }),
  markNotificationRead: vi.fn().mockResolvedValue({}),
  markAllNotificationsRead: vi.fn().mockResolvedValue(0),
}));

const OVERVIEW_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 780">
  <g id="building-admin"><rect x="10" y="10" width="80" height="60" fill="#e0e7ff" stroke="#4f46e5" /><text x="50" y="40">Administrative Block</text></g>
  <g id="landmark-faculty-parking"><rect x="120" y="10" width="40" height="40" fill="#dbeafe" stroke="#0284c7" /><text x="140" y="30">College Faculty Parking</text></g>
  <g id="landmark-lab-1"><rect x="200" y="10" width="40" height="40" fill="#e2e8f0" stroke="#64748b" /><text x="220" y="30">Lab</text></g>
</svg>`;

const ADMIN_1F_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 680">
  <g id="admin-1f-central-library"><rect x="20" y="20" width="180" height="80" fill="#e0e7ff" stroke="#4338ca" /><text x="110" y="60">Central Library / COET Library</text></g>
</svg>`;

const mockApi = {
  fetchCampusOverview: vi.fn(),
  fetchOverviewSvgText: vi.fn(),
  fetchBuildingFloors: vi.fn(),
  fetchFloorDetail: vi.fn(),
  fetchFloorSvgText: vi.fn(),
  searchCampusRooms: vi.fn(),
};

vi.mock("../services/campusMapService", () => ({
  fetchCampusOverview: () => mockApi.fetchCampusOverview(),
  fetchOverviewSvgText: () => mockApi.fetchOverviewSvgText(),
  fetchBuildingFloors: (id: number) => mockApi.fetchBuildingFloors(id),
  fetchFloorDetail: (id: number) => mockApi.fetchFloorDetail(id),
  fetchFloorSvgText: (id: number) => mockApi.fetchFloorSvgText(id),
  searchCampusRooms: (params: unknown) => mockApi.searchCampusRooms(params),
}));

function renderPage(initialEntry = "/campus-map") {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route path="/campus-map" element={<CampusMapPage />} />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("CampusMapPage & InteractiveSvgViewer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApi.fetchCampusOverview.mockResolvedValue({
      has_overview_svg: true,
      overview_svg_url: "/api/v1/campus-map/overview/svg",
      buildings: [
        {
          id: 1,
          code: "ADMIN",
          name: "Administrative Block",
          description: "Central administrative block.",
          campus_svg_element_id: "building-admin",
          accent_color: "#4f46e5",
          is_active: true,
          floor_count: 3,
          room_count: 28,
          created_at: null,
          updated_at: null,
        },
        {
          id: 5,
          code: "EEE",
          name: "EEE Department",
          description: "EEE block.",
          campus_svg_element_id: "building-eee",
          accent_color: "#059669",
          is_active: true,
          floor_count: 3,
          room_count: 29,
          created_at: null,
          updated_at: null,
        },
      ],
    });
    mockApi.fetchOverviewSvgText.mockResolvedValue(OVERVIEW_SVG);
    mockApi.fetchBuildingFloors.mockResolvedValue([
      {
        id: 10,
        building_id: 1,
        floor_number: 0,
        label: "Ground Floor",
        svg_filename: "gf.svg",
        has_floor_plan: true,
        svg_url: "/api/v1/campus-map/floors/10/svg",
        room_count: 12,
        is_active: true,
        created_at: null,
        updated_at: null,
      },
      {
        id: 11,
        building_id: 1,
        floor_number: 1,
        label: "First Floor",
        svg_filename: "1f.svg",
        has_floor_plan: true,
        svg_url: "/api/v1/campus-map/floors/11/svg",
        room_count: 11,
        is_active: true,
        created_at: null,
        updated_at: null,
      },
    ]);
    mockApi.fetchFloorDetail.mockImplementation(async (floorId: number) => ({
      id: floorId,
      building_id: 1,
      floor_number: floorId === 11 ? 1 : 0,
      label: floorId === 11 ? "First Floor" : "Ground Floor",
      has_floor_plan: true,
      room_count: 1,
      is_active: true,
      building: { id: 1, code: "ADMIN", name: "Administrative Block", accent_color: "#4f46e5" },
      rooms:
        floorId === 11
          ? [
              {
                id: 101,
                floor_id: 11,
                department_id: null,
                department: null,
                room_number: "ADMIN-1F-LIB",
                name: "Central Library / COET Library",
                room_type: "LIBRARY",
                svg_element_id: "admin-1f-central-library",
                capacity: null,
                description: "Located inside Administrative Block First Floor.",
                is_active: true,
                created_at: null,
                updated_at: null,
              },
            ]
          : [],
    }));
    mockApi.fetchFloorSvgText.mockResolvedValue(ADMIN_1F_SVG);
    mockApi.searchCampusRooms.mockResolvedValue([
      {
        id: 101,
        floor_id: 11,
        department_id: null,
        department: null,
        room_number: "ADMIN-1F-LIB",
        name: "Central Library / COET Library",
        room_type: "LIBRARY",
        svg_element_id: "admin-1f-central-library",
        capacity: null,
        description: "Located inside Administrative Block First Floor.",
        is_active: true,
        created_at: null,
        updated_at: null,
        floor: { id: 11, floor_number: 1, label: "First Floor", has_floor_plan: true, is_active: true },
        building: {
          id: 1,
          code: "ADMIN",
          name: "Administrative Block",
          campus_svg_element_id: "building-admin",
          accent_color: "#4f46e5",
          is_active: true,
        },
      },
    ]);
  });

  it("renders campus overview, landmark details, and navigates to Administrative Block 1F", async () => {
    renderPage();

    await waitFor(() => {
      expect(screen.getByText("COET Interactive Campus Navigator")).toBeInTheDocument();
    });
    expect(await screen.findByText("College Faculty Parking")).toBeInTheDocument();

    // Clicking landmark shows info card
    fireEvent.click(screen.getByRole("button", { name: "College Faculty Parking" }));
    expect(screen.getByText("Parking")).toBeInTheDocument();

    // Clicking outdoor lab clarifies it is overview-only
    fireEvent.click(screen.getByRole("button", { name: "Lab" }));
    expect(screen.getByText("Outdoor Campus Lab Block")).toBeInTheDocument();

    // Clicking Administrative Block switches to floor view
    fireEvent.click(screen.getByRole("button", { name: "Administrative Block" }));
    expect(await screen.findByRole("tab", { name: /1F — First Floor/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /1F — First Floor/i }));
    await waitFor(() => {
      expect(screen.getAllByText("Central Library / COET Library").length).toBeGreaterThan(0);
    });
  });

  it("supports global room search and jumps directly to the matching floor and room", async () => {
    renderPage();
    const input = await screen.findByLabelText("Search campus rooms");
    fireEvent.change(input, { target: { value: "COET Library" } });

    await waitFor(() => {
      expect(mockApi.searchCampusRooms).toHaveBeenCalledWith(
        expect.objectContaining({ q: "COET Library" })
      );
    });

    const hit = await screen.findByText("Central Library / COET Library");
    fireEvent.click(hit);

    await waitFor(() => {
      expect(screen.getByText("ADMIN-1F-LIB")).toBeInTheDocument();
    });
  });

  it("supports zoom in, zoom out, and reset view controls", async () => {
    renderPage();
    await screen.findByLabelText("Zoom in");
    expect(screen.getByText("100%")).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Zoom in"));
    expect(screen.getByText("125%")).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Zoom out"));
    expect(screen.getByText("100%")).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Zoom in"));
    fireEvent.click(screen.getByLabelText("Reset view"));
    expect(screen.getByText("100%")).toBeInTheDocument();
  });

  it("rejects unsafe SVG elements, attributes, and XML declarations in safe DOMParser renderer", () => {
    const { rerender } = render(
      <InteractiveSvgViewer
        svgText='<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"></svg>'
        interactiveIds={new Set()}
        resetKey="bad-dtd"
      />
    );
    expect(screen.getByText(/Unsafe XML declaration rejected/i)).toBeInTheDocument();

    rerender(
      <InteractiveSvgViewer
        svgText='<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><rect id="r1" onclick="alert(1)" width="20" height="20" /></svg>'
        interactiveIds={new Set(["r1"])}
        resetKey="strip-unsafe"
      />
    );
    expect(document.querySelector("script")).toBeNull();
    const rect = document.getElementById("r1");
    expect(rect).not.toBeNull();
    expect(rect?.getAttribute("onclick")).toBeNull();
  });
});
