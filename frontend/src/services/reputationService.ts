import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  AdminContributionEvent,
  AdminContributionsResponse,
  ReputationRulesResponse,
  ReputationSummaryResponse,
  StudentBadgeHistoryResponse,
  StudentBadgesResponse,
  StudentContributionsResponse,
} from "../types/reputation";

export async function fetchReputationRules(): Promise<ReputationRulesResponse> {
  const response = await apiClient.get<ApiResponse<ReputationRulesResponse>>("/reputation/rules");
  return response.data.data;
}

export async function fetchMyReputationSummary(): Promise<ReputationSummaryResponse> {
  const response =
    await apiClient.get<ApiResponse<ReputationSummaryResponse>>("/reputation/me/summary");
  return response.data.data;
}

export async function fetchMyContributions(params: {
  module?: string;
  status?: string;
  page?: number;
  per_page?: number;
}): Promise<StudentContributionsResponse> {
  const response = await apiClient.get<ApiResponse<StudentContributionsResponse>>(
    "/reputation/me/contributions",
    {
      params: {
        module: params.module || undefined,
        status: params.status || undefined,
        page: params.page || 1,
        per_page: params.per_page || 10,
      },
    }
  );
  return response.data.data;
}

export async function fetchMyBadges(): Promise<StudentBadgesResponse> {
  const response = await apiClient.get<ApiResponse<StudentBadgesResponse>>("/reputation/me/badges");
  return response.data.data;
}

export async function fetchMyBadgeHistory(params: {
  action?: string;
  page?: number;
  per_page?: number;
}): Promise<StudentBadgeHistoryResponse> {
  const response = await apiClient.get<ApiResponse<StudentBadgeHistoryResponse>>(
    "/reputation/me/badges/history",
    {
      params: {
        action: params.action || undefined,
        page: params.page || 1,
        per_page: params.per_page || 10,
      },
    }
  );
  return response.data.data;
}

export async function fetchAdminContributions(params: {
  user_id?: string;
  rule_code?: string;
  module?: string;
  status?: string;
  source_entity_type?: string;
  date_from?: string;
  date_to?: string;
  q?: string;
  page?: number;
  per_page?: number;
}): Promise<AdminContributionsResponse> {
  const cleanParams: Record<string, string | number> = {
    page: params.page || 1,
    per_page: params.per_page || 20,
  };
  if (params.user_id) cleanParams.user_id = params.user_id;
  if (params.rule_code) cleanParams.rule_code = params.rule_code;
  if (params.module) cleanParams.module = params.module;
  if (params.status) cleanParams.status = params.status;
  if (params.source_entity_type) cleanParams.source_entity_type = params.source_entity_type;
  if (params.date_from) cleanParams.date_from = params.date_from;
  if (params.date_to) cleanParams.date_to = params.date_to;
  if (params.q) cleanParams.q = params.q;

  const response = await apiClient.get<ApiResponse<AdminContributionsResponse>>(
    "/reputation/admin/contributions",
    { params: cleanParams }
  );
  return response.data.data;
}

export async function grantManualAward(payload: {
  user_id: number;
  points: number;
  summary: string;
  reason: string;
}): Promise<AdminContributionEvent> {
  const response = await apiClient.post<ApiResponse<{ contribution: AdminContributionEvent }>>(
    "/reputation/admin/awards",
    payload
  );
  return response.data.data.contribution;
}

export async function revokeContribution(
  eventId: number,
  reason: string
): Promise<AdminContributionEvent> {
  const response = await apiClient.post<ApiResponse<{ contribution: AdminContributionEvent }>>(
    `/reputation/admin/contributions/${eventId}/revoke`,
    { reason }
  );
  return response.data.data.contribution;
}

export async function reinstateContribution(
  eventId: number,
  reason: string
): Promise<AdminContributionEvent> {
  const response = await apiClient.post<ApiResponse<{ contribution: AdminContributionEvent }>>(
    `/reputation/admin/contributions/${eventId}/reinstate`,
    { reason }
  );
  return response.data.data.contribution;
}
