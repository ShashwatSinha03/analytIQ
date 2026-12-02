import type { AnalyticsResponse, DatasetProfile } from "../types/api";

export interface HygieneBreakdown {
  score: number;
  grade: "Excellent" | "Good" | "Needs Review";
  avgCompletenessPct: number;
  duplicatePenalty: number;
}

/**
 * Compute deterministic 0-100 Data Hygiene Score directly from DatasetProfile telemetry.
 */
export function computeHygieneScore(profile: DatasetProfile): HygieneBreakdown {
  const cols = profile.columns;
  const avgNullPct =
    cols.length > 0
      ? cols.reduce((acc, col) => acc + col.null_percentage, 0) / cols.length
      : 0;
  const avgCompletenessPct = Math.max(0, Math.min(100, 100 - avgNullPct));
  const duplicatePenalty = Math.min(25, profile.duplicate_rows_percentage * 0.8);
  const rawScore = Math.max(0, Math.min(100, avgCompletenessPct - duplicatePenalty));
  const score = Math.round(rawScore);

  const grade: HygieneBreakdown["grade"] =
    score >= 90 ? "Excellent" : score >= 75 ? "Good" : "Needs Review";

  return {
    score,
    grade,
    avgCompletenessPct,
    duplicatePenalty,
  };
}

/**
 * Format large numeric ticks compactly for SVG chart axes.
 */
export function formatCompactNumber(value: number): string {
  if (!Number.isFinite(value)) return "0";
  const abs = Math.abs(value);
  if (abs >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)}B`;
  if (abs >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  if (Number.isInteger(value)) return String(value);
  if (abs < 1 && abs > 0) return value.toFixed(3);
  return value.toFixed(1);
}

/**
 * Escape and serialize tabular rows to RFC 4180 CSV text.
 */
export function serializeRowsToCsv(
  columns: string[],
  rows: Record<string, unknown>[]
): string {
  const escapeCell = (val: unknown): string => {
    if (val === null || val === undefined) return "";
    const str = String(val);
    if (/[",\r\n]/.test(str)) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };

  const headerLine = columns.map(escapeCell).join(",");
  const dataLines = rows.map((row) =>
    columns.map((col) => escapeCell(row[col])).join(",")
  );
  return [headerLine, ...dataLines].join("\n");
}

/**
 * Trigger client-side CSV file download via Blob without backend roundtrip.
 */
export function downloadCsvFile(
  filename: string,
  columns: string[],
  rows: Record<string, unknown>[]
): void {
  const csv = serializeRowsToCsv(columns, rows);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export type InferredChartKind =
  | "timeseries"
  | "bar"
  | "correlation"
  | "comparison"
  | "none";

/**
 * Determine the optimal visualization primitive for an AnalyticsResponse.
 */
export function inferAnalyticsChartKind(
  result: AnalyticsResponse
): InferredChartKind {
  if (
    result.statistics?.analysis_type === "correlation" ||
    result.statistics?.analysis_type === "covariance"
  ) {
    return "correlation";
  }
  if (result.statistics?.analysis_type === "group_comparison") {
    return "comparison";
  }

  const rows = result.result_rows ?? result.rows ?? [];
  if (rows.length === 0 || result.result_columns.length < 2) return "none";

  if (result.time_dimension) return "timeseries";

  const cols = result.result_columns;
  const secondVal = rows[0]?.[cols[1]];
  if (typeof secondVal === "number") return "bar";

  return "none";
}
