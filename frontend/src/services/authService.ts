import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type { AuthUser, LoginPayload } from "../types/auth";

export async function loginRequest(identifier: string, password: string): Promise<LoginPayload> {
  const response = await apiClient.post<ApiResponse<LoginPayload>>("/auth/login", {
    identifier,
    password,
  });
  return response.data.data;
}

export async function changePasswordRequest(
  currentPassword: string,
  newPassword: string
): Promise<LoginPayload> {
  const response = await apiClient.post<ApiResponse<LoginPayload>>("/auth/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  });
  return response.data.data;
}

export async function fetchCurrentUser(): Promise<AuthUser> {
  const response = await apiClient.get<ApiResponse<{ user: AuthUser }>>("/auth/me");
  return response.data.data.user;
}

export async function logoutRequest(): Promise<void> {
  await apiClient.post("/auth/logout");
}
