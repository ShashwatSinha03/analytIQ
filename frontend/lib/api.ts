import {
  HealthResponse,
  DatasetListResponse,
  DatasetDetailResponse,
  DeleteDatasetResponse,
  DatasetPreviewResponse,
  DatasetSchemaResponse,
  AnalyticsRequest,
  AnalyticsResponse,
  AnomalyDetectionRequest,
  AnomalyDetectionResponse,
  ClusteringRequest,
  ClusteringResponse,
  InvestigationPlan,
  InvestigationDetailResponse,
  InvestigationReportResponse,
  InvestigationSummaryResponse,
} from "@/types/api";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000";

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

// ============================================================================
// Health & Diagnostic API
// ============================================================================

export async function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/api/v1/health");
}

// ============================================================================
// Dataset Ingestion & Profiling APIs
// ============================================================================

export async function listDatasets(): Promise<DatasetListResponse> {
  return apiRequest<DatasetListResponse>("/api/v1/datasets");
}

export async function getDatasetDetail(datasetId: string): Promise<DatasetDetailResponse> {
  return apiRequest<DatasetDetailResponse>(`/api/v1/datasets/${datasetId}`);
}

export async function deleteDataset(datasetId: string): Promise<DeleteDatasetResponse> {
  return apiRequest<DeleteDatasetResponse>(`/api/v1/datasets/${datasetId}`, {
    method: "DELETE",
  });
}

export async function uploadDataset(
  file: File,
  sheetName?: string
): Promise<DatasetDetailResponse> {
  const cleanEndpoint = "/api/v1/datasets/upload";
  const url = `${API_BASE_URL}${cleanEndpoint}`;

  const formData = new FormData();
  formData.append("file", file);
  if (sheetName) {
    formData.append("sheet_name", sheetName);
  }

  try {
    const res = await fetch(url, {
      method: "POST",
      body: formData,
      headers: {
        Accept: "application/json",
      },
    });

    if (!res.ok) {
      let errorMessage = `Upload failed (HTTP ${res.status})`;
      let errorCode = `HTTP_${res.status}`;
      try {
        const errorBody = await res.json();
        if (errorBody?.error?.message) errorMessage = errorBody.error.message;
        if (errorBody?.error?.code) errorCode = errorBody.error.code;
      } catch {
        // fallback
      }
      throw new ApiClientError(errorMessage, res.status, errorCode);
    }

    return (await res.json()) as DatasetDetailResponse;
  } catch (error) {
    if (error instanceof ApiClientError) throw error;
    const message = error instanceof Error ? error.message : "Upload network error";
    throw new ApiClientError(message, 0, "NETWORK_ERROR");
  }
}

// ============================================================================
// Data Explorer APIs
// ============================================================================

export async function getDatasetSchema(datasetId: string): Promise<DatasetSchemaResponse> {
  return apiRequest<DatasetSchemaResponse>(`/api/v1/datasets/${datasetId}/schema`);
}

export async function getDatasetPreview(
  datasetId: string,
  limit: number = 20,
  offset: number = 0
): Promise<DatasetPreviewResponse> {
  return apiRequest<DatasetPreviewResponse>(
    `/api/v1/datasets/${datasetId}/preview?limit=${limit}&offset=${offset}`
  );
}

// ============================================================================
// Analytics Engine APIs
// ============================================================================

export async function executeAnalytics(
  datasetId: string,
  request: AnalyticsRequest
): Promise<AnalyticsResponse> {
  return apiRequest<AnalyticsResponse>(`/api/v1/datasets/${datasetId}/analytics`, {
    method: "POST",
    body: JSON.stringify(request),
  });
}

// ============================================================================
// Machine Learning APIs
// ============================================================================

export async function detectAnomalies(
  datasetId: string,
  request: AnomalyDetectionRequest = {}
): Promise<AnomalyDetectionResponse> {
  return apiRequest<AnomalyDetectionResponse>(
    `/api/v1/datasets/${datasetId}/ml/anomalies`,
    {
      method: "POST",
      body: JSON.stringify(request),
    }
  );
}

export async function clusterDataset(
  datasetId: string,
  request: ClusteringRequest = {}
): Promise<ClusteringResponse> {
  return apiRequest<ClusteringResponse>(`/api/v1/datasets/${datasetId}/ml/clusters`, {
    method: "POST",
    body: JSON.stringify(request),
  });
}

// ============================================================================
// Autonomous Investigation & Reporting APIs
// ============================================================================

export async function generateInvestigationPlan(
  datasetId: string,
  question: string
): Promise<{ success: boolean; plan: InvestigationPlan }> {
  return apiRequest<{ success: boolean; plan: InvestigationPlan }>(
    `/api/v1/datasets/${datasetId}/plan`,
    {
      method: "POST",
      body: JSON.stringify({ question }),
    }
  );
}

export async function createInvestigation(
  datasetId: string,
  question: string,
  plan?: InvestigationPlan
): Promise<InvestigationDetailResponse> {
  return apiRequest<InvestigationDetailResponse>(
    `/api/v1/datasets/${datasetId}/investigations`,
    {
      method: "POST",
      body: JSON.stringify({ question, plan }),
    }
  );
}

export async function getInvestigation(
  investigationId: string
): Promise<InvestigationDetailResponse> {
  return apiRequest<InvestigationDetailResponse>(`/api/v1/investigations/${investigationId}`);
}

export async function getInvestigationReport(
  investigationId: string
): Promise<InvestigationReportResponse> {
  return apiRequest<InvestigationReportResponse>(
    `/api/v1/investigations/${investigationId}/report`
  );
}

export async function listDatasetInvestigations(
  datasetId: string
): Promise<InvestigationSummaryResponse[]> {
  return apiRequest<InvestigationSummaryResponse[]>(
    `/api/v1/datasets/${datasetId}/investigations`
  );
}

export { API_BASE_URL };
