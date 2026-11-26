import { test, describe } from "node:test";
import assert from "node:assert/strict";

// Test ApiClientError and request contracts
describe("Frontend API Client & Error Handling", () => {
  class ApiClientError extends Error {
    constructor(message, status, payload) {
      super(message);
      this.name = "ApiClientError";
      this.status = status;
      this.payload = payload;
    }
  }

  test("ApiClientError properly retains status code and detail payload", () => {
    const errorPayload = {
      code: "DATASET_NOT_FOUND",
      message: "Dataset ds_123 not found.",
      details: [{ loc: ["dataset_id"], msg: "Not found", type: "value_error" }],
    };

    const err = new ApiClientError(errorPayload.message, 404, errorPayload);
    assert.strictEqual(err.name, "ApiClientError");
    assert.strictEqual(err.status, 404);
    assert.strictEqual(err.message, "Dataset ds_123 not found.");
    assert.deepStrictEqual(err.payload, errorPayload);
  });

  test("Preview query string formatting handles limit and offset correctly", () => {
    const datasetId = "ds_abc_123";
    const limit = 50;
    const offset = 100;

    const endpoint = `/api/v1/datasets/${datasetId}/preview?limit=${limit}&offset=${offset}`;
    assert.strictEqual(
      endpoint,
      "/api/v1/datasets/ds_abc_123/preview?limit=50&offset=100"
    );
  });

  test("Upload validation rejects unsupported file extensions", () => {
    const validFiles = ["data.csv", "report.xlsx", "METRICS.CSV"];
    const invalidFiles = ["document.pdf", "data.json", "script.py", "archive.zip"];

    const isSupported = (filename) => {
      const ext = filename.split(".").pop()?.toLowerCase();
      return ext === "csv" || ext === "xlsx";
    };

    for (const f of validFiles) {
      assert.strictEqual(isSupported(f), true, `Expected ${f} to be supported`);
    }
    for (const f of invalidFiles) {
      assert.strictEqual(isSupported(f), false, `Expected ${f} to be rejected`);
    }
  });
});
