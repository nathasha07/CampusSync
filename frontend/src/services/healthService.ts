import { apiClient } from "./apiClient";
import type { ApiResponse, HealthStatus } from "../types/api";

export async function fetchHealthStatus(): Promise<HealthStatus> {
  const response = await apiClient.get<ApiResponse<HealthStatus>>("/health");
  return response.data.data;
}
