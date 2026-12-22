import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  CampusBuildingSummary,
  CampusFloorDetail,
  CampusFloorSummary,
  CampusOverviewResponse,
  CampusRoomWithContext,
  RoomSearchParams,
} from "../types/campusMap";

function stripApiPrefix(apiPath: string): string {
  return apiPath.startsWith("/api/v1") ? apiPath.slice(7) : apiPath;
}

export async function fetchCampusOverview(): Promise<CampusOverviewResponse> {
  const res = await apiClient.get<ApiResponse<CampusOverviewResponse>>("/campus-map/overview");
  return res.data.data;
}

export async function fetchOverviewSvgText(): Promise<string> {
  const res = await apiClient.get<string>("/campus-map/overview/svg", {
    responseType: "text",
  });
  return res.data;
}

export async function fetchCampusBuildings(): Promise<CampusBuildingSummary[]> {
  const res = await apiClient.get<ApiResponse<{ buildings: CampusBuildingSummary[] }>>(
    "/campus-map/buildings"
  );
  return res.data.data.buildings;
}

export async function fetchBuildingFloors(buildingId: number): Promise<CampusFloorSummary[]> {
  const res = await apiClient.get<ApiResponse<{ floors: CampusFloorSummary[] }>>(
    `/campus-map/buildings/${buildingId}/floors`
  );
  return res.data.data.floors;
}

export async function fetchFloorDetail(floorId: number): Promise<CampusFloorDetail> {
  const res = await apiClient.get<ApiResponse<{ floor: CampusFloorDetail }>>(
    `/campus-map/floors/${floorId}`
  );
  return res.data.data.floor;
}

export async function fetchFloorSvgText(floorIdOrUrl: number | string): Promise<string> {
  const path =
    typeof floorIdOrUrl === "number"
      ? `/campus-map/floors/${floorIdOrUrl}/svg`
      : stripApiPrefix(floorIdOrUrl);
  const res = await apiClient.get<string>(path, {
    responseType: "text",
  });
  return res.data;
}

export async function searchCampusRooms(
  params: RoomSearchParams
): Promise<CampusRoomWithContext[]> {
  const cleaned: Record<string, string | number> = {};
  if (params.q?.trim()) cleaned.q = params.q.trim();
  if (params.building_id) cleaned.building_id = params.building_id;
  if (params.floor_id) cleaned.floor_id = params.floor_id;
  if (params.room_type) cleaned.room_type = params.room_type;
  if (params.department_id) cleaned.department_id = params.department_id;

  const res = await apiClient.get<ApiResponse<{ rooms: CampusRoomWithContext[] }>>(
    "/campus-map/rooms/search",
    { params: cleaned }
  );
  return res.data.data.rooms;
}

export async function fetchRoomDetail(roomId: number): Promise<CampusRoomWithContext> {
  const res = await apiClient.get<ApiResponse<{ room: CampusRoomWithContext }>>(
    `/campus-map/rooms/${roomId}`
  );
  return res.data.data.room;
}
