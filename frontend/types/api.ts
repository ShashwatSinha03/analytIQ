export interface HealthResponse {
  status: string;
  version: string;
  environment: string;
  timestamp: string;
  services: Record<string, string>;
}

export interface ApiErrorDetail {
  loc?: (string | number)[];
  msg?: string;
  type?: string;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: ApiErrorDetail[];
  path?: string;
}

export interface ApiResponse<T> {
  data?: T;
  error?: ApiErrorPayload;
}
