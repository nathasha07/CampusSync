import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type { ResourceListing, ResourceReport, ResourceRequest } from "../types/resource";

export async function listResources(params: {
  q?: string;
  category?: string;
  condition?: string;
  preference?: string;
  status?: string;
  owner_id?: string;
}): Promise<ResourceListing[]> {
  const response = await apiClient.get<ApiResponse<{ listings: ResourceListing[] }>>(
    "/resources/",
    { params }
  );
  return response.data.data.listings;
}

export async function createResource(formData: FormData): Promise<ResourceListing> {
  const response = await apiClient.post<ApiResponse<{ listing: ResourceListing }>>(
    "/resources/",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data.listing;
}

export async function updateResource(
  id: number,
  updates: Partial<Pick<ResourceListing, "status" | "title" | "description">>
): Promise<ResourceListing> {
  const response = await apiClient.patch<ApiResponse<{ listing: ResourceListing }>>(
    `/resources/${id}`,
    updates
  );
  return response.data.data.listing;
}

export async function deleteResource(id: number): Promise<void> {
  await apiClient.delete(`/resources/${id}`);
}

export async function requestResource(
  listingId: number,
  message: string,
  proposedReturnDate?: string
): Promise<ResourceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ResourceRequest }>>(
    `/resources/${listingId}/requests`,
    {
      message,
      proposed_return_date: proposedReturnDate || undefined,
    }
  );
  return response.data.data.request;
}

export async function listMyResourceRequests(): Promise<ResourceRequest[]> {
  const response = await apiClient.get<ApiResponse<{ requests: ResourceRequest[] }>>(
    "/resources/requests/mine"
  );
  return response.data.data.requests;
}

export async function listIncomingResourceRequests(): Promise<ResourceRequest[]> {
  const response = await apiClient.get<ApiResponse<{ requests: ResourceRequest[] }>>(
    "/resources/requests/incoming"
  );
  return response.data.data.requests;
}

export async function decideResourceRequest(
  requestId: number,
  action: "APPROVE" | "REJECT",
  responseNote?: string
): Promise<ResourceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ResourceRequest }>>(
    `/resources/requests/${requestId}/decide`,
    { action, response_note: responseNote || "" }
  );
  return response.data.data.request;
}

export async function markResourceReturned(requestId: number): Promise<ResourceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ResourceRequest }>>(
    `/resources/requests/${requestId}/return`
  );
  return response.data.data.request;
}

export interface CompleteResourceRequestResponse {
  request: ResourceRequest;
  completed: boolean;
  reputation?: {
    awarded: boolean;
    skipped_reason: string | null;
    explanation: string | null;
  };
}

export async function completeResourceRequest(
  requestId: number
): Promise<CompleteResourceRequestResponse> {
  const response = await apiClient.post<ApiResponse<CompleteResourceRequestResponse>>(
    `/resources/requests/${requestId}/complete`
  );
  return response.data.data;
}

export async function cancelResourceRequest(requestId: number): Promise<ResourceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ResourceRequest }>>(
    `/resources/requests/${requestId}/cancel`
  );
  return response.data.data.request;
}

export async function reportResourceListing(
  listingId: number,
  reason: string
): Promise<ResourceReport> {
  const response = await apiClient.post<ApiResponse<{ report: ResourceReport }>>(
    `/resources/${listingId}/report`,
    { reason }
  );
  return response.data.data.report;
}

export async function listResourceReports(): Promise<ResourceReport[]> {
  const response = await apiClient.get<ApiResponse<{ reports: ResourceReport[] }>>(
    "/resources/admin/reports"
  );
  return response.data.data.reports;
}

export async function resolveResourceReport(
  reportId: number,
  payload: { status: "RESOLVED" | "DISMISSED"; resolution_note?: string; remove_listing?: boolean }
): Promise<ResourceReport> {
  const response = await apiClient.post<ApiResponse<{ report: ResourceReport }>>(
    `/resources/admin/reports/${reportId}/resolve`,
    payload
  );
  return response.data.data.report;
}
