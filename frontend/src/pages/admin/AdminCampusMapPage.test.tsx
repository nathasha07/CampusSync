import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "../../context/ThemeContext";
import { AdminCampusMapPage } from "./AdminCampusMapPage";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: 1,
      email: "admin@coet.ac.in",
      full_name: "System Admin",
      role: "ADMINISTRATOR",
    },
    isLoading: false,
    login: vi.fn(),
    changePassword: vi.fn(),
    logout: vi.fn(),
  }),
}));

vi.mock("../../services/bulletinService", () => ({
  listNotifications: vi.fn().mockResolvedValue({ unread_count: 0, notifications: [] }),
}));

vi.mock("../../services/adminService", () => ({
  listDepartments: vi.fn().mockResolvedValue([
    { id: 1, code: "ECE", name: "Electronics", is_active: true },
  ]),
}));

const mockApi = {
  fetchAdminBuildings: vi.fn(),
  createBuilding: vi.fn(),
  updateBuilding: vi.fn(),
  fetchAdminBuildingFloors: vi.fn(),
  createFloor: vi.fn(),
  updateFloor: vi.fn(),
  fetchAdminFloorDetail: vi.fn(),
  fetchFloorSvgElements: vi.fn(),
  uploadFloorPlanSvg: vi.fn(),
  createRoom: vi.fn(),
  updateRoom: vi.fn(),
};

vi.mock("../../services/adminCampusMapService", () => ({
  fetchAdminBuildings: () => mockApi.fetchAdminBuildings(),
  createBuilding: (p: unknown) => mockApi.createBuilding(p),
  updateBuilding: (id: number, p: unknown) => mockApi.updateBuilding(id, p),
  fetchAdminBuildingFloors: (id: number) => mockApi.fetchAdminBuildingFloors(id),
  createFloor: (id: number, p: unknown) => mockApi.createFloor(id, p),
  updateFloor: (id: number, p: unknown) => mockApi.updateFloor(id, p),
  fetchAdminFloorDetail: (id: number) => mockApi.fetchAdminFloorDetail(id),
  fetchFloorSvgElements: (id: number) => mockApi.fetchFloorSvgElements(id),
  uploadFloorPlanSvg: (id: number, f: File) => mockApi.uploadFloorPlanSvg(id, f),
  createRoom: (id: number, p: unknown) => mockApi.createRoom(id, p),
  updateRoom: (id: number, p: unknown) => mockApi.updateRoom(id, p),
}));

function renderPage() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <MemoryRouter initialEntries={["/admin/campus-map"]}>
          <AdminCampusMapPage />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("AdminCampusMapPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(window, "confirm").mockReturnValue(true);

    mockApi.fetchAdminBuildings.mockResolvedValue([
      {
        id: 1,
        code: "ADMIN",
        name: "Administrative Block",
        description: null,
        campus_svg_element_id: "building-admin",
        accent_color: "#4f46e5",
        is_active: true,
        floor_count: 3,
        room_count: 28,
        created_at: null,
        updated_at: null,
      },
      {
        id: 2,
        code: "OLD",
        name: "Inactive Test Block",
        description: null,
        campus_svg_element_id: null,
        accent_color: "#64748b",
        is_active: false,
        floor_count: 0,
        room_count: 0,
        created_at: null,
        updated_at: null,
      },
    ]);
    mockApi.fetchAdminBuildingFloors.mockResolvedValue([
      {
        id: 10,
        building_id: 1,
        floor_number: -1,
        label: "Basement 1",
        svg_filename: "b1.svg",
        has_floor_plan: true,
        svg_url: "/api/v1/campus-map/floors/10/svg",
        room_count: 1,
        is_active: true,
        created_at: null,
        updated_at: null,
      },
      {
        id: 11,
        building_id: 1,
        floor_number: 0,
        label: "Ground Floor",
        svg_filename: "gf.svg",
        has_floor_plan: true,
        svg_url: "/api/v1/campus-map/floors/11/svg",
        room_count: 1,
        is_active: true,
        created_at: null,
        updated_at: null,
      },
    ]);
    mockApi.fetchAdminFloorDetail.mockResolvedValue({
      id: 11,
      building_id: 1,
      floor_number: 0,
      label: "Ground Floor",
      svg_filename: "gf.svg",
      has_floor_plan: true,
      svg_url: "/api/v1/campus-map/floors/11/svg",
      room_count: 1,
      is_active: true,
      building: { id: 1, code: "ADMIN", name: "Administrative Block" },
      rooms: [
        {
          id: 501,
          floor_id: 11,
          department_id: null,
          department: null,
          room_number: "ADMIN-0F-ASAP",
          name: "ASAP",
          room_type: "OTHER",
          svg_element_id: "admin-0f-asap",
          capacity: null,
          description: null,
          is_active: true,
          created_at: null,
          updated_at: null,
        },
        {
          id: 502,
          floor_id: 11,
          department_id: null,
          department: null,
          room_number: "ADMIN-0F-OLD",
          name: "Archived Room",
          room_type: "OFFICE",
          svg_element_id: null,
          capacity: null,
          description: null,
          is_active: false,
          created_at: null,
          updated_at: null,
        },
      ],
    });
    mockApi.fetchFloorSvgElements.mockResolvedValue([
      {
        id: "admin-0f-asap",
        tag: "g",
        mapped_room: { room_id: 501, room_number: "ADMIN-0F-ASAP", name: "ASAP" },
      },
      { id: "admin-0f-new-slot", tag: "rect", mapped_room: null },
    ]);
    mockApi.updateRoom.mockResolvedValue({
      id: 501,
      room_number: "ADMIN-0F-ASAP",
      name: "ASAP",
      is_active: false,
    });
    mockApi.createRoom.mockResolvedValue({
      id: 503,
      room_number: "ADMIN-0F-NEW",
      name: "Help Desk",
      room_type: "OFFICE",
      is_active: true,
    });
    mockApi.uploadFloorPlanSvg.mockResolvedValue({
      id: 11,
      floor_number: 0,
      label: "Ground Floor",
      svg_filename: "new.svg",
      has_floor_plan: true,
    });
  });

  it("displays active & inactive buildings, basement ordering, and room Deactivate/Reactivate without Delete", async () => {
    renderPage();

    expect(await screen.findByText("Administrative Block")).toBeInTheDocument();
    expect(screen.getByText("Inactive Test Block")).toBeInTheDocument();
    expect(await screen.findByText(/B1 — Basement 1/i)).toBeInTheDocument();
    expect(await screen.findByText("ASAP")).toBeInTheDocument();
    expect(screen.getByText("Archived Room")).toBeInTheDocument();

    // No hard-delete button for rooms and no Overview SVG replacement section
    expect(screen.queryByRole("button", { name: /^Delete$/i })).toBeNull();
    expect(screen.queryByText(/Replace Overview SVG/i)).toBeNull();

    // Deactivate room uses PATCH updateRoom({ is_active: false })
    const asapRow = screen.getByText("ASAP").closest("tr")!;
    fireEvent.click(within(asapRow).getByRole("button", { name: "Deactivate" }));
    await waitFor(() => {
      expect(mockApi.updateRoom).toHaveBeenCalledWith(501, { is_active: false });
    });
  });

  it("opens Add Room modal with SVG element options and submits a new room", async () => {
    renderPage();
    await screen.findByText("ASAP");

    fireEvent.click(screen.getByRole("button", { name: "Add Room" }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Room Number / Code *"), {
      target: { value: "ADMIN-0F-NEW" },
    });
    fireEvent.change(screen.getByLabelText("Display Name *"), {
      target: { value: "Help Desk" },
    });
    fireEvent.change(screen.getByLabelText("Mapped SVG Element ID (optional)"), {
      target: { value: "admin-0f-new-slot" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Create Room" }));
    await waitFor(() => {
      expect(mockApi.createRoom).toHaveBeenCalledWith(
        11,
        expect.objectContaining({
          room_number: "ADMIN-0F-NEW",
          name: "Help Desk",
          svg_element_id: "admin-0f-new-slot",
          is_active: true,
        })
      );
    });
  });

  it("uploads a valid floor-plan SVG via the existing floor SVG upload endpoint", async () => {
    renderPage();
    await screen.findByText("ASAP");

    const file = new File(
      ['<svg xmlns="http://www.w3.org/2000/svg"></svg>'],
      "floor.svg",
      { type: "image/svg+xml" }
    );
    fireEvent.change(screen.getByLabelText("Choose floor-plan SVG file"), {
      target: { files: [file] },
    });
    fireEvent.click(screen.getByRole("button", { name: /Upload \/ Replace SVG/i }));

    await waitFor(() => {
      expect(mockApi.uploadFloorPlanSvg).toHaveBeenCalledWith(11, file);
    });
  });
});
