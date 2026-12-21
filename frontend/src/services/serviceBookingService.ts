import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  CampusService,
  ServiceCategory,
  ServiceRequest,
} from "../types/serviceBooking";

export async function listCatalogue(includeInactive = false): Promise<CampusService[]> {
  const response = await apiClient.get<ApiResponse<{ services: CampusService[] }>>(
    "/services/catalogue",
    { params: includeInactive ? { include_inactive: "true" } : undefined }
  );
  return response.data.data.services;
}

export async function createCatalogueService(payload: {
  name: string;
  category: ServiceCategory;
  description?: string;
}): Promise<CampusService> {
  const response = await apiClient.post<ApiResponse<{ service: CampusService }>>(
    "/services/catalogue",
    payload
  );
  return response.data.data.service;
}

export async function updateCatalogueService(
  serviceId: number,
  payload: {
    name?: string;
    category?: ServiceCategory;
    description?: string;
    is_active?: boolean;
  }
): Promise<CampusService> {
  const response = await apiClient.patch<ApiResponse<{ service: CampusService }>>(
    `/services/catalogue/${serviceId}`,
    payload
  );
  return response.data.data.service;
}

export async function listServiceRequests(params: {
  scope: "mine" | "department" | "all";
  status?: string;
  q?: string;
}): Promise<ServiceRequest[]> {
  const response = await apiClient.get<ApiResponse<{ requests: ServiceRequest[] }>>(
    "/services/requests",
    { params }
  );
  return response.data.data.requests;
}

export async function submitServiceRequest(formData: FormData): Promise<ServiceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ServiceRequest }>>(
    "/services/requests",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data.request;
}

export async function approveServiceRequest(
  requestId: number,
  note?: string
): Promise<ServiceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ServiceRequest }>>(
    `/services/requests/${requestId}/approve`,
    { note: note || "" }
  );
  return response.data.data.request;
}

export async function rejectServiceRequest(
  requestId: number,
  reason: string
): Promise<ServiceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ServiceRequest }>>(
    `/services/requests/${requestId}/reject`,
    { reason }
  );
  return response.data.data.request;
}

export async function cancelServiceRequest(
  requestId: number,
  note?: string
): Promise<ServiceRequest> {
  const response = await apiClient.post<ApiResponse<{ request: ServiceRequest }>>(
    `/services/requests/${requestId}/cancel`,
    { note: note || "" }
  );
  return response.data.data.request;
}

export async function fetchServiceLetterObjectUrl(apiPath: string): Promise<string> {
  const relative = apiPath.startsWith("/api/v1") ? apiPath.slice(7) : apiPath;
  const response = await apiClient.get(relative, { responseType: "blob" });
  return window.URL.createObjectURL(response.data);
}

export async function downloadServiceLetter(
  apiPath: string,
  filename = "request-letter.pdf"
): Promise<void> {
  const relative = apiPath.startsWith("/api/v1") ? apiPath.slice(7) : apiPath;
  const sep = relative.includes("?") ? "&" : "?";
  const response = await apiClient.get(`${relative}${sep}download=1`, {
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}
