export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  error?: ApiErrorPayload;
}

export interface HealthStatus {
  status: "healthy" | "degraded";
  app: string;
  version: string;
  timestamp: string;
  database: {
    connected: boolean;
    dialect: string;
    error: string | null;
  };
}
