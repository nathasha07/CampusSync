import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  NotificationItem,
  NotificationsQueryParams,
  NotificationsResponse,
} from "../types/notification";

export async function listNotifications(
  params: NotificationsQueryParams = {}
): Promise<NotificationsResponse> {
  const query: Record<string, string | number | boolean> = {
    unread_only: Boolean(params.unread_only),
  };
  if (params.category && params.category.trim()) {
    query.category = params.category.trim();
  }
  if (params.page !== undefined) {
    query.page = params.page;
  }
  if (params.per_page !== undefined) {
    query.per_page = params.per_page;
  }

  const response = await apiClient.get<ApiResponse<NotificationsResponse>>(
    "/notifications/",
    { params: query }
  );
  return response.data.data;
}

export async function markNotificationRead(id: number): Promise<NotificationItem> {
  const response = await apiClient.post<ApiResponse<{ notification: NotificationItem }>>(
    `/notifications/${id}/read`
  );
  return response.data.data.notification;
}

export async function markAllNotificationsRead(): Promise<number> {
  const response = await apiClient.post<ApiResponse<{ marked_count: number }>>(
    "/notifications/read-all"
  );
  return response.data.data.marked_count;
}
