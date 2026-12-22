import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  ConfirmImportResponse,
  CreateUserInput,
  Department,
  ImportBatch,
  ImportType,
  InspectExcelResponse,
  PaginatedUsersResponse,
  PreviewImportResponse,
} from "../types/admin";
import type { AuthUser } from "../types/auth";

function triggerBrowserDownload(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}

export async function listDepartments(includeInactive = false): Promise<Department[]> {
  const response = await apiClient.get<ApiResponse<{ departments: Department[] }>>(
    `/departments/?include_inactive=${includeInactive}`
  );
  return response.data.data.departments;
}

export async function createDepartment(code: string, name: string): Promise<Department> {
  const response = await apiClient.post<ApiResponse<{ department: Department }>>("/departments/", {
    code,
    name,
  });
  return response.data.data.department;
}

export async function updateDepartment(
  id: number,
  updates: Partial<Pick<Department, "code" | "name" | "is_active">>
): Promise<Department> {
  const response = await apiClient.patch<ApiResponse<{ department: Department }>>(
    `/departments/${id}`,
    updates
  );
  return response.data.data.department;
}

export async function deleteDepartment(id: number): Promise<Department> {
  const response = await apiClient.delete<ApiResponse<{ deleted_department: Department }>>(
    `/departments/${id}`
  );
  return response.data.data.deleted_department;
}

export async function downloadImportTemplate(importType: ImportType): Promise<void> {
  const response = await apiClient.get(`/admin/imports/templates/${importType}`, {
    responseType: "blob",
  });
  triggerBrowserDownload(response.data, `campussync_${importType.toLowerCase()}_template.xlsx`);
}

export async function inspectExcelFile(
  file: File,
  importType: ImportType,
  sheetName?: string
): Promise<InspectExcelResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("import_type", importType);
  if (sheetName) form.append("sheet_name", sheetName);

  const response = await apiClient.post<ApiResponse<InspectExcelResponse>>(
    "/admin/imports/inspect",
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data;
}

export async function previewExcelImport(
  file: File,
  importType: ImportType,
  mapping: Record<string, string>,
  sheetName: string
): Promise<PreviewImportResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("import_type", importType);
  form.append("sheet_name", sheetName);
  form.append("mapping", JSON.stringify(mapping));

  const response = await apiClient.post<ApiResponse<PreviewImportResponse>>(
    "/admin/imports/preview",
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data;
}

export async function confirmExcelImport(
  file: File,
  importType: ImportType,
  mapping: Record<string, string>,
  sheetName: string
): Promise<ConfirmImportResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("import_type", importType);
  form.append("sheet_name", sheetName);
  form.append("mapping", JSON.stringify(mapping));

  const response = await apiClient.post<ApiResponse<ConfirmImportResponse>>(
    "/admin/imports/confirm",
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data;
}

export async function listImportBatches(): Promise<ImportBatch[]> {
  const response = await apiClient.get<ApiResponse<{ batches: ImportBatch[] }>>(
    "/admin/imports/batches"
  );
  return response.data.data.batches;
}

export async function downloadErrorReport(batchId: number): Promise<void> {
  const response = await apiClient.get(`/admin/imports/batches/${batchId}/errors`, {
    responseType: "blob",
  });
  triggerBrowserDownload(response.data, `campussync_import_errors_batch_${batchId}.xlsx`);
}

export async function downloadCredentialReport(reportToken: string): Promise<void> {
  const response = await apiClient.get(`/admin/imports/credential-reports/${reportToken}`, {
    responseType: "blob",
  });
  triggerBrowserDownload(response.data, "campussync_temporary_credentials_ONCE.xlsx");
}

export async function searchAdminUsers(params: {
  q?: string;
  role?: string;
  is_active?: string;
  page?: number;
}): Promise<PaginatedUsersResponse> {
  const response = await apiClient.get<ApiResponse<PaginatedUsersResponse>>("/admin/users/", {
    params,
  });
  return response.data.data;
}

export async function createSingleUser(
  input: CreateUserInput
): Promise<{ user: AuthUser; credential_report_token: string }> {
  const response = await apiClient.post<
    ApiResponse<{ user: AuthUser; credential_report_token: string }>
  >("/admin/users/", input);
  return response.data.data;
}

export async function updateAdminUser(
  userId: number,
  updates: Record<string, unknown>
): Promise<AuthUser> {
  const response = await apiClient.patch<ApiResponse<{ user: AuthUser }>>(
    `/admin/users/${userId}`,
    updates
  );
  return response.data.data.user;
}

export async function resetAdminUserPassword(
  userId: number
): Promise<{ user: AuthUser; credential_report_token: string }> {
  const response = await apiClient.post<
    ApiResponse<{ user: AuthUser; credential_report_token: string }>
  >(`/admin/users/${userId}/reset-password`);
  return response.data.data;
}
