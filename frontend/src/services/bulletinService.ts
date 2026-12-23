import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type { BulletinItem } from "../types/bulletin";
import type { NotificationsResponse } from "../types/notification";
import {
  listNotifications as fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "./notificationService";

export async function listBulletins(params: {
  content_type?: string;
  q?: string;
  category?: string;
  priority?: string;
}): Promise<BulletinItem[]> {
  const response = await apiClient.get<ApiResponse<{ bulletins: BulletinItem[] }>>(
    "/bulletins/",
    { params }
  );
  return response.data.data.bulletins;
}

export async function listMyBulletins(): Promise<BulletinItem[]> {
  const response = await apiClient.get<ApiResponse<{ bulletins: BulletinItem[] }>>(
    "/bulletins/mine"
  );
  return response.data.data.bulletins;
}

export async function listArchivedBulletins(params: {
  content_type?: string;
  status?: string;
  q?: string;
}): Promise<BulletinItem[]> {
  const response = await apiClient.get<ApiResponse<{ bulletins: BulletinItem[] }>>(
    "/bulletins/archive",
    { params }
  );
  return response.data.data.bulletins;
}

export async function createBulletin(formData: FormData): Promise<BulletinItem> {
  const response = await apiClient.post<ApiResponse<{ bulletin: BulletinItem }>>(
    "/bulletins/",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data.bulletin;
}

export async function updateBulletin(
  id: number,
  updates: Record<string, unknown>
): Promise<BulletinItem> {
  const response = await apiClient.patch<ApiResponse<{ bulletin: BulletinItem }>>(
    `/bulletins/${id}`,
    updates
  );
  return response.data.data.bulletin;
}

export async function deleteBulletin(id: number): Promise<void> {
  await apiClient.delete(`/bulletins/${id}`);
}

export async function markBulletinRead(id: number): Promise<void> {
  await apiClient.post(`/bulletins/${id}/read`);
}

export async function openAuthenticatedAttachment(apiPath: string, filename = "attachment"): Promise<void> {
  const relative = apiPath.startsWith("/api/v1") ? apiPath.slice(7) : apiPath;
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

export async function listNotifications(unreadOnly = false): Promise<NotificationsResponse> {
  return fetchNotifications({ unread_only: unreadOnly });
}

export { markNotificationRead, markAllNotificationsRead };
