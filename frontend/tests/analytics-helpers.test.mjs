import { test, describe } from "node:test";
import assert from "node:assert/strict";
import {
  computeHygieneScore,
  formatCompactNumber,
  serializeRowsToCsv,
  inferAnalyticsChartKind,
} from "../lib/analytics-helpers.ts";

describe("Frontend Analytics & Visualization Helpers", () => {
  describe("computeHygieneScore", () => {
    test("returns 100 Excellent when zero nulls and zero duplicates", () => {
      const profile = {
        dataset_id: "ds_1",
        duplicate_rows_count: 0,
        duplicate_rows_percentage: 0,
        columns: [
          {
            name: "id",
            inferred_type: "numeric",
            null_count: 0,
            null_percentage: 0,
            non_null_count: 100,
            unique_count: 100,
            duplicate_count: 0,
            candidate_datetime: false,
            candidate_identifier: true,
          },
          {
            name: "segment",
            inferred_type: "categorical",
            null_count: 0,
            null_percentage: 0,
            non_null_count: 100,
            unique_count: 3,
            duplicate_count: 97,
            candidate_datetime: false,
            candidate_identifier: false,
          },
        ],
        warnings: [],
      };

      const res = computeHygieneScore(profile);
      assert.strictEqual(res.score, 100);
      assert.strictEqual(res.grade, "Excellent");
      assert.strictEqual(res.avgCompletenessPct, 100);
    });

    test("penalizes high null rates and duplicates deterministically", () => {
      const profile = {
        dataset_id: "ds_2",
        duplicate_rows_count: 20,
        duplicate_rows_percentage: 20,
        columns: [
          {
            name: "col_a",
            inferred_type: "numeric",
            null_count: 30,
            null_percentage: 30,
            non_null_count: 70,
            unique_count: 50,
            duplicate_count: 20,
            candidate_datetime: false,
            candidate_identifier: false,
          },
        ],
        warnings: [],
      };

      const res = computeHygieneScore(profile);
      // 70% completeness - (20 * 0.8 = 16) = 54
      assert.strictEqual(res.score, 54);
      assert.strictEqual(res.grade, "Needs Review");
    });
  });

  describe("formatCompactNumber", () => {
    test("formats scales across K, M, B, decimals, and negative values", () => {
      assert.strictEqual(formatCompactNumber(1500), "1.5K");
      assert.strictEqual(formatCompactNumber(-2500000), "-2.5M");
      assert.strictEqual(formatCompactNumber(3200000000), "3.2B");
      assert.strictEqual(formatCompactNumber(42), "42");
      assert.strictEqual(formatCompactNumber(0.4567), "0.457");
      assert.strictEqual(formatCompactNumber(Number.NaN), "0");
    });
  });

  describe("serializeRowsToCsv", () => {
    test("escapes commas, quotes, newlines, and renders null as empty field", () => {
      const csv = serializeRowsToCsv(
        ["id", "notes", "score"],
        [
          { id: 1, notes: 'Hello, "world"', score: 9.5 },
          { id: 2, notes: null, score: 10 },
        ]
      );
      assert.strictEqual(
        csv,
        'id,notes,score\n1,"Hello, ""world""",9.5\n2,,10'
      );
    });
  });

  describe("inferAnalyticsChartKind", () => {
    const baseResponse = {
      dataset_id: "ds_1",
      total_matching_records: 10,
      total_rows: 10,
      returned_rows: 2,
      result_columns: ["category", "revenue"],
      result_rows: [
        { category: "Tech", revenue: 1200 },
        { category: "Retail", revenue: 800 },
      ],
      execution_duration_ms: 4.1,
      applied_limit: 50,
      applied_offset: 0,
      warnings: [],
    };

    test("selects correlation, comparison, timeseries, and bar appropriately", () => {
      assert.strictEqual(inferAnalyticsChartKind(baseResponse), "bar");
      assert.strictEqual(
        inferAnalyticsChartKind({
          ...baseResponse,
          time_dimension: { column: "created_at", interval: "monthly" },
        }),
        "timeseries"
      );
      assert.strictEqual(
        inferAnalyticsChartKind({
          ...baseResponse,
          statistics: {
            analysis_type: "correlation",
            method: "pearson",
            sample_size: 50,
            coefficient: 0.72,
            p_value: 0.001,
            interpretation: "Correlation does not imply causation.",
          },
        }),
        "correlation"
      );
      assert.strictEqual(
        inferAnalyticsChartKind({
          ...baseResponse,
          statistics: {
            analysis_type: "group_comparison",
            method: "descriptive_comparison",
            sample_size: 50,
            coefficient: null,
            p_value: null,
            interpretation: "Descriptive comparison across groups.",
          },
        }),
        "comparison"
      );
      assert.strictEqual(
        inferAnalyticsChartKind({
          ...baseResponse,
          result_rows: [],
        }),
        "none"
      );
    });
  });
});
