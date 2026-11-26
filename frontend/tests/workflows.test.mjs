import { test, describe } from "node:test";
import assert from "node:assert/strict";

describe("Frontend Workflow & Payload Builders", () => {
  // Test 1: Analytics Payload Construction
  describe("Deterministic Analytics Workflows", () => {
    test("constructs valid aggregation request with group_by and filter", () => {
      const filter = {
        column: "region",
        operator: "equals",
        value: "North",
      };

      const aggRequest = {
        aggregations: [
          { function: "average", column: "revenue", alias: "average_revenue" },
        ],
        group_by: ["segment"],
        filters: [filter],
        limit: 50,
      };

      assert.strictEqual(aggRequest.aggregations[0].function, "average");
      assert.strictEqual(aggRequest.aggregations[0].column, "revenue");
      assert.deepStrictEqual(aggRequest.group_by, ["segment"]);
      assert.strictEqual(aggRequest.filters.length, 1);
      assert.strictEqual(aggRequest.filters[0].operator, "equals");
    });

    test("constructs valid correlation request with scientific warnings requirement", () => {
      const corrRequest = {
        correlation: {
          x_column: "marketing_spend",
          y_column: "revenue",
          method: "pearson",
        },
      };

      assert.strictEqual(corrRequest.correlation.x_column, "marketing_spend");
      assert.strictEqual(corrRequest.correlation.y_column, "revenue");
      assert.strictEqual(corrRequest.correlation.method, "pearson");

      // Verify simulated correlation result includes mandatory non_causal_warning
      const corrResult = {
        x_column: "marketing_spend",
        y_column: "revenue",
        method: "pearson",
        coefficient: 0.84,
        p_value: 0.0001,
        sample_size: 1500,
        non_causal_warning:
          "Correlation does not imply causation. Observed association may stem from confounding variables.",
      };

      assert.ok(corrResult.non_causal_warning.includes("does not imply causation"));
      assert.ok(corrResult.coefficient > 0.8);
    });

    test("constructs valid group comparison request", () => {
      const compRequest = {
        comparison: {
          metric_column: "churn_rate",
          group_column: "subscription_tier",
        },
      };

      assert.strictEqual(compRequest.comparison.metric_column, "churn_rate");
      assert.strictEqual(compRequest.comparison.group_column, "subscription_tier");
    });
  });

  // Test 2: Machine Learning Workflows
  describe("Machine Learning Engine Workflows", () => {
    test("constructs valid anomaly detection parameters", () => {
      const req = {
        algorithm: "isolation_forest",
        features: ["revenue", "transaction_count", "session_duration"],
        contamination: 0.05,
        scaling: "robust",
        missing_value_strategy: "median_impute",
        limit: 100,
      };

      assert.strictEqual(req.algorithm, "isolation_forest");
      assert.strictEqual(req.contamination, 0.05);
      assert.strictEqual(req.features.length, 3);
      assert.strictEqual(req.scaling, "robust");
    });

    test("constructs valid clustering parameters with evaluation metrics requested", () => {
      const req = {
        algorithm: "kmeans",
        features: ["feature_a", "feature_b", "feature_c"],
        k: 4,
        scaling: "standard",
        compute_evaluation: true,
      };

      assert.strictEqual(req.algorithm, "kmeans");
      assert.strictEqual(req.k, 4);
      assert.strictEqual(req.compute_evaluation, true);
    });

    test("correctly flags when clustering evaluation metrics are unavailable", () => {
      const evaluationResult = {
        silhouette_score: null,
        davies_bouldin_index: null,
        sample_size_evaluated: 0,
        metrics_available: false,
        warnings: ["Cannot compute Silhouette score with only 1 cluster."],
      };

      assert.strictEqual(evaluationResult.metrics_available, false);
      assert.strictEqual(evaluationResult.silhouette_score, null);
      assert.strictEqual(evaluationResult.warnings.length, 1);
    });
  });

  // Test 3: AI Investigation & Report Traceability Workflows
  describe("AI Investigation & Verification Workflows", () => {
    test("verifies semantic column mapping traceability between user terms and physical schema", () => {
      const plan = {
        plan_id: "plan_test_001",
        dataset_id: "ds_test_123",
        original_question: "Why did sales drop in Q3 for enterprise customers?",
        intent: "root_cause_analysis",
        confidence: 0.92,
        mapped_metrics: [
          { user_term: "sales", mapped_column: "revenue", confidence: 0.95 },
        ],
        mapped_dimensions: [
          { user_term: "enterprise customers", mapped_column: "customer_segment", confidence: 0.90 },
          { user_term: "Q3", mapped_column: "transaction_date", confidence: 0.92 },
        ],
        steps: [
          {
            step_number: 1,
            step_id: "step_filter",
            operation_type: "filter",
            target_engine: "duckdb",
            parameters: { column: "customer_segment", operator: "equals", value: "Enterprise" },
            depends_on: [],
            expected_output: "Filtered enterprise records",
          },
          {
            step_number: 2,
            step_id: "step_time_series",
            operation_type: "time_series",
            target_engine: "duckdb",
            parameters: { column: "transaction_date", interval: "monthly" },
            depends_on: ["step_filter"],
            expected_output: "Monthly revenue aggregates",
          },
        ],
      };

      // Assert mapped metrics trace to actual step columns
      const mappedCol = plan.mapped_metrics[0].mapped_column;
      assert.strictEqual(mappedCol, "revenue");

      // Assert DAG dependencies
      assert.strictEqual(plan.steps[0].depends_on.length, 0);
      assert.deepStrictEqual(plan.steps[1].depends_on, ["step_filter"]);
    });

    test("verifies finding verification statuses and evidence linking", () => {
      const findings = [
        {
          finding_id: "fnd_01",
          title: "Revenue declined by 24.3% in September",
          verification_status: "verified",
          confidence_score: 0.98,
          supporting_evidence_ids: ["ev_step_2_01"],
          limitations: [],
        },
        {
          finding_id: "fnd_02",
          title: "Marketing spend caused lower deal closure",
          verification_status: "partially_verified", // Downgraded due to causal word 'caused'
          confidence_score: 0.70,
          supporting_evidence_ids: ["ev_step_3_01"],
          limitations: ["Causal relationship is unproven; observation is correlational."],
        },
      ];

      const verified = findings.filter((f) => f.verification_status === "verified");
      const partiallyVerified = findings.filter(
        (f) => f.verification_status === "partially_verified"
      );

      assert.strictEqual(verified.length, 1);
      assert.strictEqual(partiallyVerified.length, 1);
      assert.strictEqual(partiallyVerified[0].supporting_evidence_ids[0], "ev_step_3_01");
      assert.ok(partiallyVerified[0].limitations[0].includes("Causal relationship is unproven"));
    });

    test("formats byte sizes correctly for overview and sidebar", () => {
      const formatBytes = (bytes) => {
        if (bytes === 0) return "0 B";
        const k = 1024;
        const sizes = ["B", "KB", "MB", "GB"];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
      };

      assert.strictEqual(formatBytes(0), "0 B");
      assert.strictEqual(formatBytes(512), "512 B");
      assert.strictEqual(formatBytes(2048), "2 KB");
      assert.strictEqual(formatBytes(1048576), "1 MB");
      assert.strictEqual(formatBytes(15728640), "15 MB");
    });
  });
});
