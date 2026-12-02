/**
 * Comprehensive API domain models matching FastAPI Pydantic v2 schemas.
 */

// ============================================================================
// System & Error Schemas
// ============================================================================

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

// ============================================================================
// Dataset & Ingestion Schemas
// ============================================================================

export interface DatasetMetadata {
  dataset_id: string;
  original_filename: string;
  file_format: "csv" | "xlsx";
  file_size_bytes: number;
  upload_timestamp: string;
  row_count: number;
  column_count: number;
  selected_sheet?: string | null;
}

export interface DatasetListResponse {
  total: number;
  datasets: DatasetMetadata[];
}

export interface DeleteDatasetResponse {
  success: boolean;
  message: string;
  dataset_id: string;
}

// ============================================================================
// Profiling Schemas
// ============================================================================

export interface CategoricalValueFrequency {
  value: string;
  count: number;
  percentage: number;
}

export interface CategoricalSummary {
  top_values: CategoricalValueFrequency[];
  is_high_cardinality: boolean;
}

export interface NumericSummary {
  mean: number | null;
  median: number | null;
  std: number | null;
  min: number | null;
  max: number | null;
  q25: number | null;
  q75: number | null;
}

export interface QualityWarning {
  code: string;
  severity: "info" | "warning" | "error";
  column?: string | null;
  message: string;
}

export interface ColumnProfile {
  name: string;
  inferred_type: "numeric" | "categorical" | "datetime" | "boolean" | "text";
  null_count: number;
  null_percentage: number;
  non_null_count: number;
  unique_count: number;
  duplicate_count: number;
  candidate_datetime: boolean;
  candidate_identifier: boolean;
  numeric_summary?: NumericSummary | null;
  categorical_summary?: CategoricalSummary | null;
}

export interface DatasetProfile {
  dataset_id: string;
  duplicate_rows_count: number;
  duplicate_rows_percentage: number;
  columns: ColumnProfile[];
  warnings: QualityWarning[];
}

export interface DatasetDetailResponse {
  metadata: DatasetMetadata;
  profile: DatasetProfile;
}

// ============================================================================
// Data Explorer & Preview Schemas
// ============================================================================

export interface DatasetPreviewResponse {
  dataset_id: string;
  columns: string[];
  rows: Record<string, unknown>[];
  total_rows: number;
  limit: number;
  offset: number;
}

export interface ColumnSchemaInfo {
  name: string;
  inferred_type: string;
  nullable: boolean;
  unique_count: number;
  candidate_datetime: boolean;
  candidate_identifier: boolean;
}

export interface DatasetSchemaResponse {
  dataset_id: string;
  original_filename: string;
  file_format: string;
  row_count: number;
  column_count: number;
  columns: ColumnSchemaInfo[];
}

// ============================================================================
// Deterministic Analytics Schemas
// ============================================================================

export type FilterOperator =
  | "equals"
  | "not_equals"
  | "greater_than"
  | "greater_than_or_equal"
  | "less_than"
  | "less_than_or_equal"
  | "contains"
  | "starts_with"
  | "is_null"
  | "is_not_null"
  | "in"
  | "between";

export interface FilterClause {
  column: string;
  operator: FilterOperator;
  value?: unknown;
}

export type AggregationFunction =
  | "count"
  | "count_distinct"
  | "sum"
  | "average"
  | "median"
  | "minimum"
  | "maximum"
  | "standard_deviation"
  | "variance";

export interface AggregationClause {
  column?: string | null;
  function: AggregationFunction;
  alias?: string | null;
}

export type TimeInterval = "daily" | "weekly" | "monthly" | "quarterly" | "yearly";

export interface TimeDimension {
  column: string;
  interval: TimeInterval;
  alias?: string | null;
}

export interface SortClause {
  column: string;
  direction?: "asc" | "desc";
}

export interface CorrelationRequest {
  x_column: string;
  y_column: string;
  method?: "pearson" | "spearman";
}

export interface StatisticalComparisonRequest {
  metric_column: string;
  group_column: string;
}

export interface GroupRankingRequest {
  order_by: string;
  direction?: "asc" | "desc";
  top_n?: number;
  partition_by?: string[] | null;
  ranking_method?: "dense_rank" | "rank" | "row_number";
  rank_alias?: string | null;
  include_rank_in_output?: boolean;
}

export interface AnalyticsRequest {
  columns?: string[] | null;
  filters?: FilterClause[] | null;
  aggregations?: AggregationClause[] | null;
  group_by?: string[] | null;
  time_dimension?: TimeDimension | null;
  sort_by?: SortClause[] | null;
  limit?: number | null;
  offset?: number | null;
  correlation?: CorrelationRequest | null;
  comparison?: StatisticalComparisonRequest | null;
  group_ranking?: GroupRankingRequest | null;
}

export interface CorrelationResult {
  x_column: string;
  y_column: string;
  method: string;
  coefficient: number;
  p_value?: number | null;
  sample_size: number;
  non_causal_warning: string;
}

export interface GroupComparisonMetrics {
  count: number;
  mean?: number | null;
  median?: number | null;
  std?: number | null;
  min?: number | null;
  max?: number | null;
  q25?: number | null;
  q75?: number | null;
}

export interface GroupComparisonResult {
  metric_column: string;
  group_column: string;
  groups: Record<string, GroupComparisonMetrics>;
  overall: GroupComparisonMetrics;
  t_test?: {
    t_statistic: number;
    p_value: number;
    group_a: string;
    group_b: string;
  } | null;
  mann_whitney?: {
    u_statistic: number;
    p_value: number;
    group_a: string;
    group_b: string;
  } | null;
  warnings?: string[];
}

export interface StatisticalAnalysisResult {
  analysis_type: "correlation" | "covariance" | "group_comparison" | string;
  method?: string | null;
  sample_size: number;
  coefficient?: number | null;
  p_value?: number | null;
  interpretation: string;
}

export interface AnalyticsResponse {
  dataset_id: string;
  operation_type?: string;
  selected_columns?: string[];
  total_matching_records: number;
  total_rows: number;
  returned_rows: number;
  total_rows_analyzed?: number;
  result_rows_count?: number;
  result_columns: string[];
  result_rows?: Record<string, unknown>[];
  rows?: Record<string, unknown>[];
  statistics?: StatisticalAnalysisResult | null;
  time_dimension?: TimeDimension | null;
  execution_duration_ms: number;
  applied_limit: number;
  applied_offset: number;
  warnings: string[];
  execution_status?: string;
}

// ============================================================================
// Machine Learning Schemas
// ============================================================================

export interface AnomalyRequestContributingFeature {
  feature: string;
  value: unknown;
  robust_z_score?: number;
  z_score?: number;
  deviation?: string;
}

export interface AnomalyDetectionRequest {
  algorithm?: "isolation_forest" | "robust_zscore";
  features?: string[] | null;
  contamination?: number;
  n_estimators?: number;
  z_score_threshold?: number;
  scaling?: "standard" | "robust" | "minmax" | "none";
  missing_value_strategy?: "drop" | "median_impute" | "mean_impute";
  limit?: number;
}

export interface AnomalyRecord {
  row_index: number;
  is_anomaly: boolean;
  anomaly_score: number;
  original_features: Record<string, unknown>;
  contributing_features: AnomalyRequestContributingFeature[];
  explanation: string;
}

export interface PreprocessingSummary {
  initial_rows: number;
  processed_rows: number;
  dropped_rows: number;
  selected_features: string[];
  dropped_features: string[];
  encoded_feature_names: string[];
  encoded_dimension: number;
  scaling_applied: string;
  missing_value_handling: string;
  notes: string[];
}

export interface AnomalyDetectionResponse {
  dataset_id: string;
  algorithm: string;
  total_rows_analyzed: number;
  anomalies_detected: number;
  anomaly_percentage: number;
  preprocessing_summary: PreprocessingSummary;
  anomalies: AnomalyRecord[];
  execution_duration_ms: number;
  warnings: string[];
}

export interface ClusteringRequest {
  algorithm?: "kmeans" | "dbscan";
  features?: string[] | null;
  n_clusters?: number;
  eps?: number;
  min_samples?: number;
  scaling?: "standard" | "robust" | "minmax" | "none";
  missing_value_strategy?: "drop" | "median_impute" | "mean_impute";
  compute_evaluation?: boolean;
  limit?: number;
}

export interface ClusterSummary {
  cluster_id: number;
  is_noise: boolean;
  observation_count: number;
  percentage: number;
  feature_means: Record<string, number>;
  feature_medians: Record<string, number>;
  categorical_modes?: Record<string, unknown> | null;
  distinguishing_features: string[];
}

export interface ClusteringEvaluationMetrics {
  silhouette_score?: number | null;
  davies_bouldin_index?: number | null;
  calinski_harabasz_score?: number | null;
  sample_size_evaluated: number;
  metrics_available: boolean;
  explanation: Record<string, string>;
  warnings: string[];
}

export interface ClusterAssignmentRecord {
  row_index: number;
  cluster_id: number;
  is_noise: boolean;
  original_features: Record<string, unknown>;
}

export interface ClusteringResponse {
  dataset_id: string;
  algorithm: string;
  total_rows_analyzed: number;
  cluster_count: number;
  noise_count: number;
  noise_percentage: number;
  clusters: ClusterSummary[];
  cluster_centers?: Record<string, Record<string, number>> | null;
  evaluation?: ClusteringEvaluationMetrics | null;
  sample_assignments: ClusterAssignmentRecord[];
  preprocessing_summary: PreprocessingSummary;
  execution_duration_ms: number;
  warnings: string[];
}

// ============================================================================
// Investigation & Reporting Schemas
// ============================================================================

export type InvestigationStatus =
  | "pending"
  | "planning"
  | "validating"
  | "running"
  | "completed"
  | "partially_completed"
  | "failed"
  | "cancelled";

export type StepExecutionStatus = "pending" | "running" | "completed" | "failed" | "skipped";

export type VerificationStatus = "verified" | "partially_verified" | "rejected" | "unverified";

export type FindingCategory =
  | "direct_observation"
  | "trend_pattern"
  | "anomaly"
  | "statistical_relationship"
  | "cluster_profile";

export interface PlanStep {
  step_number: number;
  step_id: string;
  description: string;
  operation_type: string;
  target_engine: string;
  parameters: Record<string, unknown>;
  depends_on: string[];
  expected_output: string;
}

export interface PlanAssumption {
  statement: string;
  category: "verified" | "inferred" | "unverified";
  evidence?: string | null;
}

export interface InvestigationPlan {
  plan_id: string;
  dataset_id: string;
  original_question: string;
  intent: string;
  confidence: number;
  requires_clarification: boolean;
  clarification?: {
    reason: string;
    question: string;
    candidates: string[];
  } | null;
  mapped_metrics?: { user_term: string; mapped_column: string | null; confidence: number }[];
  mapped_dimensions?: { user_term: string; mapped_column: string | null; confidence: number }[];
  steps: PlanStep[];
  assumptions?: PlanAssumption[];
  warnings?: string[];
  limitations?: string[];
}

export interface StepExecutionRecord {
  step_id: string;
  step_number: number;
  operation_type: string;
  target_engine: string;
  status: StepExecutionStatus;
  parameters: Record<string, unknown>;
  started_at: string;
  completed_at?: string | null;
  duration_ms?: number | null;
  error_message?: string | null;
  evidence_ids?: string[];
}

export interface EvidenceRecord {
  evidence_id: string;
  investigation_id: string;
  step_id: string;
  operation_type: string;
  source_dataset_id: string;
  referenced_columns: string[];
  applied_filters?: Record<string, unknown>[];
  aggregations_and_groupings?: Record<string, unknown>;
  result_summary: Record<string, unknown>;
  sample_size: number;
  execution_timestamp: string;
  execution_duration_ms: number;
  warnings?: string[];
  result_provenance: string;
}

export interface FindingRecord {
  finding_id: string;
  title: string;
  description: string;
  category: FindingCategory;
  supporting_evidence_ids: string[];
  relevant_metrics: string[];
  confidence_score?: number | null;
  limitations: string[];
  verification_status: VerificationStatus;
  verification_notes?: string | null;
  requires_further_investigation: boolean;
}

export interface InvestigationReport {
  report_id: string;
  investigation_id: string;
  dataset_id: string;
  dataset_filename: string;
  original_question: string;
  generated_at: string;
  executive_summary: string;
  investigation_overview: Record<string, unknown>;
  methodology: string[];
  key_findings: FindingRecord[];
  supporting_evidence: EvidenceRecord[];
  statistical_observations: string[];
  anomalies_and_patterns: string[];
  limitations_and_assumptions: string[];
  unanswered_questions: string[];
  execution_summary: Record<string, unknown>;
}

export interface InvestigationRecord {
  investigation_id: string;
  dataset_id: string;
  question: string;
  status: InvestigationStatus;
  created_at: string;
  completed_at?: string | null;
  plan: InvestigationPlan;
  step_records: StepExecutionRecord[];
  evidence: EvidenceRecord[];
  findings: FindingRecord[];
  report?: InvestigationReport | null;
  errors: string[];
  warnings: string[];
}

export interface InvestigationDetailResponse {
  success: boolean;
  investigation: InvestigationRecord;
}

export interface InvestigationReportResponse {
  success: boolean;
  report: InvestigationReport;
}

export interface InvestigationSummaryResponse {
  investigation_id: string;
  dataset_id: string;
  question: string;
  status: InvestigationStatus;
  created_at: string;
  completed_at?: string | null;
  step_count: number;
  completed_steps: number;
  finding_count: number;
}
