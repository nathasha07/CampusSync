export interface NotificationItem {
  id: number;
  category: string;
  title: string;
  message: string;
  link_path: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string | null;
}

export interface NotificationPagination {
  page: number;
  per_page: number;
  total: number;
  total_pages: number;
}

export interface NotificationsQueryParams {
  unread_only?: boolean;
  category?: string;
  page?: number;
  per_page?: number;
}

export interface NotificationsResponse {
  notifications: NotificationItem[];
  unread_count: number;
  pagination: NotificationPagination;
  categories: string[];
}
