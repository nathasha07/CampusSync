import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  AnalyticsDateParams,
  ComplaintAnalyticsResponse,
  DepartmentAnalyticsResponse,
  ModuleAnalyticsResponse,
  OverviewAnalyticsResponse,
  ServiceAnalyticsResponse,
} from "../types/analytics";

function cleanDateParams(params: AnalyticsDateParams) {
  return {
    date_from: params.date_from || undefined,
    date_to: params.date_to || undefined,
  };
}

export async function fetchAnalyticsOverview(
  params: AnalyticsDateParams
): Promise<OverviewAnalyticsResponse> {
  const response = await apiClient.get<ApiResponse<OverviewAnalyticsResponse>>(
    "/analytics/overview",
    { params: cleanDateParams(params) }
  );
  return response.data.data;
}

export async function fetchAnalyticsDepartments(
  params: AnalyticsDateParams & { include_inactive?: boolean }
): Promise<DepartmentAnalyticsResponse> {
  const response = await apiClient.get<ApiResponse<DepartmentAnalyticsResponse>>(
    "/analytics/departments",
    {
      params: {
        ...cleanDateParams(params),
        include_inactive: params.include_inactive ? "true" : undefined,
      },
    }
  );
  return response.data.data;
}

export async function fetchAnalyticsComplaints(
  params: AnalyticsDateParams
): Promise<ComplaintAnalyticsResponse> {
  const response = await apiClient.get<ApiResponse<ComplaintAnalyticsResponse>>(
    "/analytics/complaints",
    { params: cleanDateParams(params) }
  );
  return response.data.data;
}

export async function fetchAnalyticsServices(
  params: AnalyticsDateParams
): Promise<ServiceAnalyticsResponse> {
  const response = await apiClient.get<ApiResponse<ServiceAnalyticsResponse>>(
    "/analytics/services",
    { params: cleanDateParams(params) }
  );
  return response.data.data;
}

export async function fetchAnalyticsModules(
  params: AnalyticsDateParams
): Promise<ModuleAnalyticsResponse> {
  const response = await apiClient.get<ApiResponse<ModuleAnalyticsResponse>>(
    "/analytics/modules",
    { params: cleanDateParams(params) }
  );
  return response.data.data;
}
