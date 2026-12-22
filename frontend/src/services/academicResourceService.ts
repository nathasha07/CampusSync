import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  AcademicResource,
  AcademicResourceReport,
  AcademicResourceType,
  AcademicSubjectSummary,
} from "../types/academicResource";

export async function listAcademicResources(params: {
  scope?: "all" | "mine";
  department_id?: string;
  semester?: string;
  resource_type?: string;
  subject?: string;
  q?: string;
  include_removed?: boolean;
}): Promise<AcademicResource[]> {
  const response = await apiClient.get<ApiResponse<{ resources: AcademicResource[] }>>(
    "/academic-resources/",
    {
      params: {
        ...params,
        include_removed: params.include_removed ? "true" : undefined,
      },
    }
  );
  return response.data.data.resources;
}

export async function listAcademicSubjects(params?: {
  department_id?: string;
  semester?: string;
}): Promise<AcademicSubjectSummary[]> {
  const response = await apiClient.get<ApiResponse<{ subjects: AcademicSubjectSummary[] }>>(
    "/academic-resources/subjects",
    { params }
  );
  return response.data.data.subjects;
}

export async function uploadAcademicResource(formData: FormData): Promise<AcademicResource> {
  const response = await apiClient.post<ApiResponse<{ resource: AcademicResource }>>(
    "/academic-resources/",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data.resource;
}

export async function updateAcademicResource(
  resourceId: number,
  payload: {
    title?: string;
    description?: string;
    subject_name?: string;
    subject_code?: string;
    semester?: number;
    department_id?: number;
    resource_type?: AcademicResourceType;
  }
): Promise<AcademicResource> {
  const response = await apiClient.patch<ApiResponse<{ resource: AcademicResource }>>(
    `/academic-resources/${resourceId}`,
    payload
  );
  return response.data.data.resource;
}

export async function removeAcademicResource(
  resourceId: number,
  note?: string
): Promise<AcademicResource> {
  const response = await apiClient.delete<ApiResponse<{ resource: AcademicResource }>>(
    `/academic-resources/${resourceId}`,
    { data: { note: note || "" } }
  );
  return response.data.data.resource;
}

export async function restoreAcademicResource(
  resourceId: number,
  note?: string
): Promise<AcademicResource> {
  const response = await apiClient.post<ApiResponse<{ resource: AcademicResource }>>(
    `/academic-resources/${resourceId}/restore`,
    { note: note || "" }
  );
  return response.data.data.resource;
}

export async function verifyAcademicResource(
  resourceId: number,
  note?: string
): Promise<{ resource: AcademicResource; reputation_awarded: boolean }> {
  const response = await apiClient.post<
    ApiResponse<{ resource: AcademicResource; reputation_awarded: boolean }>
  >(`/academic-resources/${resourceId}/verify`, { note: note || "" });
  return response.data.data;
}

export async function reportAcademicResource(
  resourceId: number,
  reason: string
): Promise<AcademicResourceReport> {
  const response = await apiClient.post<ApiResponse<{ report: AcademicResourceReport }>>(
    `/academic-resources/${resourceId}/report`,
    { reason }
  );
  return response.data.data.report;
}

export async function listAcademicResourceReports(
  status?: string
): Promise<AcademicResourceReport[]> {
  const response = await apiClient.get<ApiResponse<{ reports: AcademicResourceReport[] }>>(
    "/academic-resources/admin/reports",
    { params: status ? { status } : undefined }
  );
  return response.data.data.reports;
}

export async function resolveAcademicResourceReport(
  reportId: number,
  payload: {
    action: "DISMISS" | "REMOVE_RESOURCE";
    resolution_note: string;
  }
): Promise<AcademicResourceReport> {
  const response = await apiClient.post<ApiResponse<{ report: AcademicResourceReport }>>(
    `/academic-resources/admin/reports/${reportId}/resolve`,
    payload
  );
  return response.data.data.report;
}

export async function downloadAcademicResource(
  downloadUrl: string,
  filename: string
): Promise<void> {
  const relative = downloadUrl.startsWith("/api/v1") ? downloadUrl.slice(7) : downloadUrl;
  const response = await apiClient.get(relative, { responseType: "blob" });
  const url = window.URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}

export async function fetchAcademicPdfPreviewUrl(downloadUrl: string): Promise<string> {
  const relative = downloadUrl.startsWith("/api/v1") ? downloadUrl.slice(7) : downloadUrl;
  const sep = relative.includes("?") ? "&" : "?";
  const response = await apiClient.get(`${relative}${sep}preview=1`, { responseType: "blob" });
  return window.URL.createObjectURL(response.data);
}
