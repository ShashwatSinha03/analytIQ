import { HealthResponse } from "@/types/api";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export class ApiClientError extends Error {
  public status?: number;
  public code?: string;

  constructor(message: string, status?: number, code?: string) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

/**
 * Base fetcher providing centralized error handling and URL resolution.
 */
export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const cleanEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${API_BASE_URL}${cleanEndpoint}`;

  try {
    const res = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        ...options.headers,
      },
    });

    if (!res.ok) {
      let errorMessage = `HTTP Error ${res.status}: ${res.statusText}`;
      let errorCode = `HTTP_${res.status}`;

      try {
        const errorBody = await res.json();
        if (errorBody?.error?.message) {
          errorMessage = errorBody.error.message;
        }
        if (errorBody?.error?.code) {
          errorCode = errorBody.error.code;
        }
      } catch {
        // Fallback to text status if JSON parsing fails
      }

      throw new ApiClientError(errorMessage, res.status, errorCode);
    }

    return (await res.json()) as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    const message =
      error instanceof Error ? error.message : "Failed to connect to backend server";
    throw new ApiClientError(message, 0, "NETWORK_ERROR");
  }
}

/**
 * Fetch health status from FastAPI backend.
 */
export async function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/api/v1/health");
}

export { API_BASE_URL };
