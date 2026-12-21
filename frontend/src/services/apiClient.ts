import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "/api/v1";
export const TOKEN_STORAGE_KEY = "campussync_access_token";

export const apiClient = axios.create({
  baseURL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
  withCredentials: true,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function extractApiErrorMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const apiErr = err.response?.data?.error;
    if (apiErr?.details && Array.isArray(apiErr.details) && apiErr.details.length > 0) {
      return `${apiErr.message} ${apiErr.details.join(" ")}`;
    }
    if (typeof apiErr?.message === "string") {
      return apiErr.message;
    }
  }
  return err instanceof Error ? err.message : fallback;
}
