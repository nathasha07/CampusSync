import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type { DashboardSummaryResponse, UserProfileDetails } from "../types/dashboard";

export async function fetchDashboardSummary(): Promise<DashboardSummaryResponse> {
  const response = await apiClient.get<ApiResponse<DashboardSummaryResponse>>("/dashboard/summary");
  return response.data.data;
}

export async function fetchMyProfile(): Promise<UserProfileDetails> {
  const response = await apiClient.get<ApiResponse<{ profile: UserProfileDetails }>>("/profile/");
  return response.data.data.profile;
}

export async function updateMyProfile(updates: {
  phone?: string;
  bio?: string;
  avatar_url?: string;
}): Promise<UserProfileDetails> {
  const response = await apiClient.patch<ApiResponse<{ profile: UserProfileDetails }>>(
    "/profile/",
    updates
  );
  return response.data.data.profile;
}
