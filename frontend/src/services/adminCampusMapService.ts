import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  CampusBuildingSummary,
  CampusFloorDetail,
  CampusFloorSummary,
  CampusRoom,
  RoomType,
} from "../types/campusMap";

export interface SvgElementInfo {
  id: string;
  tag: string;
  mapped_room: {
    room_id: number;
    room_number: string;
    name: string;
  } | null;
}

export interface BuildingPayload {
  code?: string;
  name?: string;
  description?: string | null;
  campus_svg_element_id?: string | null;
  accent_color?: string | null;
  is_active?: boolean;
}

export interface FloorPayload {
  floor_number?: number;
  label?: string;
  is_active?: boolean;
}

export interface RoomPayload {
  room_number?: string;
  name?: string;
  room_type?: RoomType;
  department_id?: number | null;
  svg_element_id?: string | null;
  capacity?: number | null;
  description?: string | null;
  is_active?: boolean;
}

export async function fetchAdminBuildings(): Promise<CampusBuildingSummary[]> {
  const res = await apiClient.get<ApiResponse<{ buildings: CampusBuildingSummary[] }>>(
    "/campus-map/buildings",
    { params: { include_inactive: "true" } }
  );
  return res.data.data.buildings;
}

export async function createBuilding(
  payload: Required<Pick<BuildingPayload, "code" | "name">> & BuildingPayload
): Promise<CampusBuildingSummary> {
  const res = await apiClient.post<ApiResponse<{ building: CampusBuildingSummary }>>(
    "/campus-map/buildings",
    payload
  );
  return res.data.data.building;
}

export async function updateBuilding(
  buildingId: number,
  payload: BuildingPayload
): Promise<CampusBuildingSummary> {
  const res = await apiClient.patch<ApiResponse<{ building: CampusBuildingSummary }>>(
    `/campus-map/buildings/${buildingId}`,
    payload
  );
  return res.data.data.building;
}

export async function fetchAdminBuildingFloors(
  buildingId: number
): Promise<CampusFloorSummary[]> {
  const res = await apiClient.get<ApiResponse<{ floors: CampusFloorSummary[] }>>(
    `/campus-map/buildings/${buildingId}/floors`,
    { params: { include_inactive: "true" } }
  );
  return res.data.data.floors;
}

export async function createFloor(
  buildingId: number,
  payload: Required<Pick<FloorPayload, "floor_number" | "label">> & FloorPayload
): Promise<CampusFloorSummary> {
  const res = await apiClient.post<ApiResponse<{ floor: CampusFloorSummary }>>(
    `/campus-map/buildings/${buildingId}/floors`,
    payload
  );
  return res.data.data.floor;
}

export async function updateFloor(
  floorId: number,
  payload: FloorPayload
): Promise<CampusFloorSummary> {
  const res = await apiClient.patch<ApiResponse<{ floor: CampusFloorSummary }>>(
    `/campus-map/floors/${floorId}`,
    payload
  );
  return res.data.data.floor;
}

export async function fetchAdminFloorDetail(floorId: number): Promise<CampusFloorDetail> {
  const res = await apiClient.get<ApiResponse<{ floor: CampusFloorDetail }>>(
    `/campus-map/floors/${floorId}`
  );
  return res.data.data.floor;
}

export async function fetchFloorSvgElements(floorId: number): Promise<SvgElementInfo[]> {
  const res = await apiClient.get<ApiResponse<{ elements: SvgElementInfo[] }>>(
    `/campus-map/floors/${floorId}/svg-elements`
  );
  return res.data.data.elements;
}

export async function uploadFloorPlanSvg(
  floorId: number,
  file: File
): Promise<CampusFloorSummary> {
  const form = new FormData();
  form.append("floor_plan", file);
  const res = await apiClient.post<ApiResponse<{ floor: CampusFloorSummary }>>(
    `/campus-map/floors/${floorId}/svg`,
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return res.data.data.floor;
}

export async function createRoom(
  floorId: number,
  payload: Required<Pick<RoomPayload, "room_number" | "name" | "room_type">> & RoomPayload
): Promise<CampusRoom> {
  const res = await apiClient.post<ApiResponse<{ room: CampusRoom }>>(
    `/campus-map/floors/${floorId}/rooms`,
    payload
  );
  return res.data.data.room;
}

export async function updateRoom(
  roomId: number,
  payload: RoomPayload
): Promise<CampusRoom> {
  const res = await apiClient.patch<ApiResponse<{ room: CampusRoom }>>(
    `/campus-map/rooms/${roomId}`,
    payload
  );
  return res.data.data.room;
}
