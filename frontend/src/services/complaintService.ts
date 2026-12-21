import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type { Complaint, StaffOption } from "../types/complaint";

export async function listComplaints(params: {
  scope: "mine" | "assigned" | "all";
  status?: string;
  category?: string;
  q?: string;
}): Promise<Complaint[]> {
  const response = await apiClient.get<ApiResponse<{ complaints: Complaint[] }>>(
    "/complaints/",
    { params }
  );
  return response.data.data.complaints;
}

export async function submitComplaint(formData: FormData): Promise<Complaint> {
  const response = await apiClient.post<ApiResponse<{ complaint: Complaint }>>(
    "/complaints/",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data.complaint;
}

export async function assignComplaint(
  complaintId: number,
  payload: {
    assigned_department_id?: number;
    assigned_to_user_id?: number;
    note?: string;
  }
): Promise<Complaint> {
  const response = await apiClient.post<ApiResponse<{ complaint: Complaint }>>(
    `/complaints/${complaintId}/assign`,
    payload
  );
  return response.data.data.complaint;
}

export async function updateComplaintStatus(
  complaintId: number,
  payload: {
    status: string;
    staff_response?: string;
    resolution_remarks?: string;
  }
): Promise<Complaint> {
  const response = await apiClient.post<ApiResponse<{ complaint: Complaint }>>(
    `/complaints/${complaintId}/status`,
    payload
  );
  return response.data.data.complaint;
}

export async function reopenComplaint(complaintId: number, reason: string): Promise<Complaint> {
  const response = await apiClient.post<ApiResponse<{ complaint: Complaint }>>(
    `/complaints/${complaintId}/reopen`,
    { reason }
  );
  return response.data.data.complaint;
}

export async function listComplaintStaffOptions(): Promise<StaffOption[]> {
  const response = await apiClient.get<ApiResponse<{ staff: StaffOption[] }>>(
    "/complaints/admin/staff-options"
  );
  return response.data.data.staff;
}
