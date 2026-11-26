# AnalytIQ — System Architecture Specification

## 1. Executive Summary

AnalytIQ is an AI-powered data investigation platform designed for rigorous, evidence-backed exploratory data analysis, hypothesis testing, anomaly detection, and automated analytical reporting.

Unlike generic conversational data agents, AnalytIQ prioritises **analytical correctness and reproducibility over conversational fluency**. The system is architected as a modular monolith separating presentation, API routing, deterministic statistical computation, and probabilistic LLM reasoning.

---

## 2. High-Level Architecture

The platform consists of two principal tiers:
1. **Frontend Client (Next.js 15 / React 19 / TypeScript / Tailwind CSS)**: Workspace shell, interactive visualization canvas, and streaming analytical feedback.
2. **Backend Engine (FastAPI / Python 3.12 / Pydantic / DuckDB / SciPy / Scikit-learn)**: Analytical computation, in-process columnar data processing, statistical validation, and controlled agent execution.

```mermaid
graph TD
    subgraph Client Tier [Frontend - Next.js 15 App Router]
        UI[Workspace Shell & Visualizations]
        API_Client[Centralized API Client / Hooks]
    end

    subgraph API Tier [Backend - FastAPI]
        Router["/api/v1 Router"]
        Middleware[CORS, Logging & Exception Handlers]
        Config[Pydantic Settings & Env Validation]
    end

    subgraph Analytical Core [Data & ML Foundation]
        DuckDB[(DuckDB In-Process Engine)]
        SciPy[SciPy / NumPy / Pandas Statistics]
        Sklearn[Scikit-learn Anomaly & ML Engine]
    end

    subgraph AI & Orchestration Layer [Controlled Reasoning - Future Sprints]
        LLM_Adapter[LLM Provider Abstraction - Groq]
        Graph[LangGraph State Machine Workflows]
    end

    UI --> API_Client
    API_Client -->|REST / JSON| Router
    Router --> Middleware
    Middleware --> Config
    Router --> DuckDB
    Router --> SciPy
    Router --> Sklearn
    Router --> LLM_Adapter
    LLM_Adapter --> Graph
```

---

## 3. Tier Responsibilities

### 3.1 Frontend Responsibilities (Next.js 15)
- **User Workspace**: Present dataset summaries, query input interfaces, and investigation findings.
- **Client-Side State**: Coordinate active investigation threads and query history.
- **Typed API Abstraction**: Interface with backend endpoints through strongly typed DTOs via `@/lib/api`.
- **Zero Business Logic**: No raw statistical computation or SQL interpretation occurs in the frontend.

### 3.2 Backend Responsibilities (FastAPI)
- **Modular Monolith**: Clean boundaries between ingestion, analytics, ML, and LLM reasoning.
- **Input Validation**: Enforce strict Pydantic schemas on all incoming requests.
- **Deterministic Computation**: Execute aggregation and statistical operations using DuckDB, SciPy, and Pandas.
- **Sanitized Error Reporting**: Catch domain and system exceptions centrally, ensuring internal stack traces and raw data are never leaked.

---

## 4. Analytical Pipeline

### 4.1 Ingestion & Profiling Engine (Implemented in Sprint 1)
- **Supported Formats**: CSV (`.csv`) and Excel (`.xlsx`).
- **Validation Pipeline**: Extension check, binary sniffing (null-byte detection for CSV, ZIP signature and OpenXML workbook inspection for XLSX), chunked stream upload with hard byte-limit enforcement, and row count limit checks.
- **Storage Abstraction (`StorageBackend`)**: Original files are saved byte-for-byte in controlled storage (`LocalFileStorage`) under UUID-named files, protected against path traversal.
- **Metadata Persistence (`MetadataStore`)**: Clean abstraction for cataloging dataset records and statistical profiles (`LocalMetadataStore` with atomic JSON writes), ready for seamless PostgreSQL/Supabase integration in future sprints.
- **Profiling Engine (`profiler.py`)**:
  - Inferred types: `numeric`, `categorical`, `datetime`, `boolean`, `text`.
  - Non-mutating candidate identification: candidate datetime detection and candidate key/identifier detection.
  - Descriptive statistics: mean, median, standard deviation, quartiles (Q25, Q75), minimum, maximum.
  - Frequency distributions: top-K categories with occurrence counts and percentages.
  - Data-quality warnings: duplicate rows, completely empty columns, high missingness (>20%), constant columns, inconsistent mixed types, and high cardinality.

### 4.2 Analytical Execution Engine (Implemented in Sprint 2)
- **Engine Architecture**: Deterministic, non-LLM computation pipeline combining DuckDB (vectorized query execution), Pandas/NumPy (data ingestion & manipulation), and SciPy (bivariate correlation & rank analysis).
- **Execution Pipeline**:
  1. **Schema & Preview Retrieval**: Immediate introspection of column data types, nullability, and top-N data row previews (`/schema` and `/preview` endpoints).
  2. **Query Planning & Validation (`QueryPlanner`)**: Validates requested columns against the stored dataset profile, validates operator type compatibility (e.g., arithmetic aggregations only on numeric columns; date truncation only on datetime or parseable date columns), and enforces pagination limits (`DEFAULT_ANALYTICS_LIMIT=100`, `MAX_ANALYTICS_LIMIT=10000`).
  3. **SQL Compilation & Parameterization (`QueryBuilder`)**: Compiles validated query plans into deterministic DuckDB SQL. Column and table names are enclosed in double quotes using `quote_identifier()` to prevent injection; filter literals are bound via positional parameter placeholders (`?`). Arbitrary client SQL is strictly rejected.
  4. **Dataset Loading & Sandboxing (`DatasetLoader`)**: Spawns isolated in-process DuckDB instances (`:memory:`) with `enable_external_access=False` and worker thread caps (`DUCKDB_THREADS`). Registered virtual tables are populated directly from the local file storage via Pandas DataFrames for CSV and XLSX files.
  5. **Watchdog Timeout Protection (`duckdb_timeout_watchdog`)**: Each execution runs under a background watchdog timer. If query duration exceeds `QUERY_TIMEOUT_SECONDS` (or user override), DuckDB's C++ worker threads are safely interrupted via `connection.interrupt()`, connection resources are immediately released, and a structured HTTP 504 error is returned.
  6. **Group-Wise Window Ranking (`group_ranking`)**: Compiles windowed CTE expressions (`ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`) partitioned by group/time dimensions and filtered by `WHERE rank <= top_n`, supporting queries like "top 5 categories by revenue for each month".
  7. **Bivariate Statistics & Correlation Engine (`statistics.py`)**: Computes sample covariance, Pearson correlation coefficient ($r$), and Spearman rank correlation ($\rho$) with $p$-values. Strictly enforces zero-variance and $N < 2$ edge case guards, and attaches explicit non-causal warnings.
  8. **Group Comparisons**: Performs comparative descriptive analytics (mean, median, standard deviation, count, min, max) across distinct categorical cohorts.
  9. **Result Formatting (`result_formatter.py`)**: Sanitizes infinities/NaNs, standardizes ISO 8601 timestamps, records execution duration, and constructs typed `AnalyticsResponse` payloads.

### 4.3 Machine Learning Engine (Implemented in Sprint 3)
- **Engine Architecture**: Unsupervised machine learning and statistical outlier detection engine built with Scikit-learn, SciPy, and NumPy.
- **Execution Pipeline**:
  1. **Preprocessing Pipeline (`MLPreprocessor`)**:
     - Automated conservative feature selection: selects continuous numeric features and low-cardinality categoricals ($\le 10$ unique values), while strictly excluding candidate identifiers and timestamps.
     - Robust missing-value handling: supports row dropping or median/mode imputation.
     - Infinite-value sanitization: converts non-finite floats to NaN before imputation.
     - Constant column detection: drops columns with zero empirical variance.
     - Dimensionality control: prevents one-hot feature explosion with cardinality ceilings (`ML_HIGH_CARDINALITY_THRESHOLD=30`, `ML_MAX_ENCODED_DIMENSIONS=100`).
     - Feature scaling: `StandardScaler`, `RobustScaler`, `MinMaxScaler`, or unscaled pass-through.
     - Original row reference preservation: tracks zero-based indices back to source observations.
  2. **Anomaly Detection Pipeline (`AnomalyDetector`)**:
     - **Isolation Forest**: Multivariate tree-based isolation scoring (`sklearn.ensemble.IsolationForest`) with normalized anomaly scores.
     - **Robust Z-Score / MAD Baseline**: Median absolute deviation outlier scoring ($\text{Z} \ge 3.0$), resilient against extreme skew.
     - **Supporting Indicator Heuristics**: Calculates robust Z-scores on anomalous rows to highlight individual deviating features without asserting causal attribution.
  3. **Clustering Pipeline (`Clusterer`)**:
     - **K-Means**: Configurable cluster formation ($2 \le k \le 20$), multiple random initializations, and cluster centers mapped back to original feature scale via inverse-scaling.
     - **DBSCAN**: Density-based spatial clustering isolating arbitrary-shaped groups and explicitly flagging noise points (`cluster_id = -1`).
     - **Cluster Profiling**: Computes feature means, medians, population counts, and distinguishing feature characteristics relative to global empirical averages.
  4. **Cluster Evaluation (`evaluate_clusters`)**:
     - Mathematical metrics: Silhouette Coefficient, Davies-Bouldin Index, and Calinski-Harabasz Variance Ratio Criterion.
     - Deterministic representative subsampling for large datasets ($N > 5000$).
     - Strict edge-case protection: safely disables metrics for single-cluster results, all-noise DBSCAN, or $N < 3$.

### 4.4 AI Question Understanding & Planning Layer (Implemented in Sprint 4)
- **Engine Architecture**: Natural language understanding, semantic column mapping, and deterministic plan compilation layer powered by Groq API (hosted LLM inference) and deterministic Pydantic/Python validators.
- **Components & Execution Flow**:
  1. **Hosted LLM Client (`GroqClient`)**:
     - Async HTTP requests via `httpx.AsyncClient` targeting Groq API (`GROQ_MODEL=llama-3.3-70b-versatile`).
     - Hardened retry policy with exponential backoff for transient errors (429 rate limit, 5xx gateway/server errors).
     - Dedicated exception mapping: `LLMConfigurationException`, `LLMRateLimitException`, `LLMTimeoutException`, `LLMServiceUnavailableException`, and `LLMParseException`.
     - Zero leakage of API keys in logs, exceptions, or client payloads.
  2. **Dataset Context Builder (`DatasetContextBuilder`)**:
     - Extracts bounded, token-efficient metadata summaries from dataset profiling reports (row/column counts, candidate metrics, candidate dates, candidate dimensions, candidate identifiers, and numeric/categorical statistics).
     - Enforces column limits (`LLM_CONTEXT_MAX_COLUMNS=50`) to protect context boundaries without passing raw dataset rows.
  3. **Intent Classifier (`IntentClassifier`)**:
     - Structured JSON classification across 9 analytical intents (`aggregation`, `comparison`, `trend_analysis`, `correlation_analysis`, `anomaly_investigation`, `segmentation_and_clustering`, `ranking`, `exploratory_analysis`, `unsupported_or_ambiguous`).
     - Refined temporal semantics: Metric declines and trajectory changes (e.g. "Why did revenue decrease in September?") map primarily to `trend_analysis` or `comparison`, treating anomaly detection only as a supporting capability rather than equating every decrease with an anomaly.
     - Ambiguity detection: Identifies underspecified queries and multi-year temporal ambiguities, formulating focused clarification questions.
  4. **Semantic Column Mapper & Consistency (`SemanticMapper`)**:
     - Resolves natural language user terminology to physical dataset columns with confidence scoring and ambiguity flags.
     - Deterministic-first: prioritized exact matching, normalized stemming, and domain synonyms.
     - Column Mapping Consistency: Every column referenced in execution step parameters, filters, grouping dimensions, and ML feature sets is verified against `mapped_metrics` and `mapped_dimensions`. Unmapped or nonexistent columns fail validation.
  5. **Deterministic Plan Validator (`PlanValidator`)**:
     - Structural security boundary: Uses strict Pydantic operation parameter schemas (`AggregateParameters`, `TimeSeriesParameters`, `CompareParameters`, `CorrelateParameters`, `RankParameters`, `AnomalyParameters`, `ClusterParameters`) with `extra="forbid"`, enforcing strict type constraints, parameter ranges, and operation allowlists.
     - Prohibits model-generated code: Regex scanners supplement structural validation by blocking SQL keywords (`SELECT`, `INSERT`, `DROP`, `UNION`, `--`, `;`) and Python primitives (`import`, `eval`, `exec`, `os.system`).
     - Validates step dependencies (DAG ordering without forward references or cycles) and enforces step ceilings (`LLM_MAX_PLAN_STEPS=10`).
  6. **Categorized Assumption Engine**:
     - Classifies assumptions into `verified` (grounded in metadata), `inferred` (contextually deduced, e.g. single-year temporal inference), and `unverified` (e.g. unspecified timezone or external business context). Multi-year datasets without specified year trigger interactive clarification.
  7. **Planning API (`POST /api/v1/datasets/{dataset_id}/plan`)**:
     - Generates structured, validated `InvestigationPlan` with `execution_status: "not_executed"`. Never triggers autonomous execution.

### 4.5 Autonomous Investigation & Verification Engine (Implemented in Sprint 5)
- **Engine Architecture**: Controlled multi-step execution orchestration, deterministic evidence collection, mathematical/causal verification, and structured report synthesis.
- **Components & Execution Flow**:
  1. **Investigation Lifecycle Coordinator (`InvestigationOrchestrator`)**:
     - State machine: `pending` -> `planning` -> `validating` -> `running` -> `completed` / `partially_completed` / `failed` / `cancelled`.
     - Plan input flexibility: Accepts user-provided pre-validated `InvestigationPlan` or automatically triggers `InvestigationPlanner`.
     - Pre-execution validation: Re-validates plan DAG structure and schemas against physical dataset metadata (`PlanValidator`).
  2. **Dependency Resolution & DAG Scheduling (`DependencyResolver`)**:
     - Builds execution graph from `step.depends_on` relationships.
     - Detects circular dependencies (`CycleDetectedException`) and verifies step existence.
     - Topologically sorts steps into linear, deterministic execution batches.
     - Runtime failure isolation: If a prerequisite step fails, dependent downstream steps are marked `skipped`, allowing independent branches to continue and producing a `partially_completed` outcome.
  3. **Execution Context Manager (`ExecutionContextManager`)**:
     - Manages bounded intermediate context propagation between steps.
     - Summarizes prior step results (sample size, column names, metric aggregates, outliers) rather than storing full uncompressed table rows in memory.
  4. **Step Execution Dispatcher (`StepExecutor`)**:
     - Execution boundary parameter validation: Validates step parameters against strict Pydantic schemas (`OPERATION_PARAMETER_SCHEMAS`) with `extra="forbid"`.
     - Engine dispatching: Routes deterministic analytical operations (`aggregate`, `filter`, `time_series`, `compare`, `correlate`, `rank`) to `AnalyticsEngine` (DuckDB/SciPy), and unsupervised learning operations (`detect_anomalies`, `cluster`) to `MLEngine` (scikit-learn).
     - Execution telemetry: Captures start/completion ISO timestamps, elapsed duration in milliseconds, status, and error stack trace sanitization.
  5. **Evidence Collector (`EvidenceCollector`)**:
     - Extracts structured `EvidenceRecord`s directly from engine responses (`AnalyticsResponse`, `AnomalyDetectionResponse`, `ClusteringResponse`).
     - Bounds result rows (`MAX_EVIDENCE_ROWS=50`) to prevent memory exhaustion.
     - Preserves full provenance: records dataset ID, originating step ID, execution engine, referenced columns, sample sizes, and calculation formulas.
  6. **Deterministic Finding Generator (`FindingGenerator`)**:
     - Computes verifiable domain findings based strictly on mathematical formulas:
       - Time-series: Percentage trajectory change ($\frac{v_{end} - v_{start}}{v_{start}} \times 100$) and period extremum points.
       - Statistical comparisons: Cohort percentage differences ($\frac{\mu_A - \mu_B}{\mu_B} \times 100$) and $t$-test / Mann-Whitney $U$ significance.
       - Correlation: Direction, magnitude, and $p$-value with explicit non-causal warnings.
       - Outlier detection: Flagged anomaly counts, empirical contamination rates, and feature deviation indicators.
       - Clustering: Discovered partition counts, noise observations, and Silhouette separation scores.
  7. **Independent Finding Verifier (`FindingVerifier`)**:
     - Verification boundary: Validates mathematical correctness by independently recalculating cited metrics from supporting evidence records.
     - Tolerance threshold: Matches cited percentages within $\pm 0.01\%$.
     - Non-causal enforcement: Downgrades causal phrasing ("caused", "drove", "led to") in correlation or unsupervised clustering findings from `verified` to `partially_verified` with appended scientific caveats.
     - Missing evidence detection: Flags findings lacking supporting evidence IDs as `unverified`.
  8. **Structured Report Builder (`ReportBuilder`)**:
     - Deterministic-first synthesis: Constructs markdown reports, key findings, and answered/unanswered question lists from verified findings and step execution records.
     - LLM narrative enhancement: When Groq API is available and enabled, generates an executive narrative summary grounded strictly in verified findings.
     - Guaranteed offline fallback: If LLM is unreachable, disabled, or unconfigured, falls back gracefully to a deterministic templated executive summary with zero degradation of evidence or numbers.
  9. **Investigation Persistence (`LocalInvestigationStore`)**:
     - Persists investigation records and reports atomically to JSON storage (`data/investigations/<id>.json`).
     - Supports full lifecycle retrieval and listing across server restarts.

### 4.6 Frontend & Product Integration Architecture (Sprint 6)
- **Framework & Runtime**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide-React.
- **Design System & Visual Ethos (`unslop`)**:
  - Dark graphite surfaces (`#0f0f10`, `#141415`, `#19191b`, `#232325`), crisp neutral borders (`border-neutral-800`), clean typography, quiet chrome, zero glowing gradient slop.
- **Components & Workspace Views**:
  1. **Workspace Navigation & Sidebar (`Sidebar.tsx`)**:
     - Live dataset list with row/column counts, file formats, and upload timestamps.
     - Single-click dataset selection, active item state, and confirmation-guarded deletion.
  2. **Dataset Overview (`DatasetOverview.tsx`)**:
     - High-level KPIs (rows, columns, format, size, duplicate rows count and percentage).
     - Automated quality diagnostics and warning alerts.
     - Comprehensive column profile table with inferred types, null percentages, unique counts, distribution parameters (mean, median, std, min, max), and column detail inspector.
  3. **Data Explorer (`DataExplorer.tsx`)**:
     - Paginated dataset preview (`/api/v1/datasets/{id}/preview`) with configurable limits (25, 50, 100 rows).
     - Bounded memory rendering ensuring browser responsiveness on large datasets.
  4. **Deterministic Analytics Workspace (`AnalyticsWorkspace.tsx`)**:
     - Form-based structured analytical query constructor: Aggregation & Grouping, Time Series, Pearson/Spearman Correlation, Group Statistical Comparisons (t-test / Mann-Whitney), and Top-N Ranking.
     - Interactive filter builder (numeric, string, null checks).
     - Tabular results, execution duration metrics, and mandatory scientific non-causal warnings.
  5. **Machine Learning Workspace (`MLWorkspace.tsx`)**:
     - Anomaly Detection: Multivariate Isolation Forest and Robust MAD Z-score with contamination rate, feature scaling, and missing value strategies. Outlier table with anomaly scores and contributing feature z-scores.
     - Clustering: K-Means and DBSCAN with Silhouette and Davies-Bouldin evaluation metrics, noise point counting, and cluster centroid profiles.
  6. **AI Investigation Workspace (`InvestigationWorkspace.tsx`)**:
     - Natural language question formulation.
     - Plan compilation preview showing semantic column mappings (user term to physical column), execution DAG, and clarification alerts.
     - Synchronous execution monitoring with step-by-step telemetry, elapsed durations, and evidence provenance tracking.
     - Past investigation history list.
  7. **Investigation Report View (`InvestigationReportView.tsx`)**:
     - Executive summary narrative grounded in verified findings.
     - Verified vs Partially Verified findings breakdown with confidence scores and limitations.
     - Full evidence provenance table showing sample sizes, calculation formulas, and referenced columns.
     - Export / print capability.
  8. **Dataset Ingestion Modal (`DatasetUploadModal.tsx`)**:
     - Drag-and-drop file upload for CSV and XLSX formats with sheet selection support and progress indicator.

### 4.7 Evaluation, Hardening & Deployment Architecture (Sprint 7)
- **Multi-Layer Evaluation & Verification**:
  - `test_evaluation_suite.py`: Synthetic benchmark fixtures with exact mathematical ground truths. Enforces invariant preservation for correlation ($r=1.0$), statistical hypotheses ($p < 0.05$), cluster separation ($Silhouette > 0.85$, $DB < 0.40$), and DAG cycle detection.
  - `test_ai_reliability.py`: Rigorous evaluation of the Groq LLM planning and narrative synthesis pipeline under adversarial and failure conditions (hallucinated columns, prompt injection, numerical drift, unsupported causal assertion rejection, speculative explanation rejection, and deterministic fallback report generation).
  - `test_benchmarks.py`: Empirical performance benchmarking across 1K, 10K, and 50K row datasets, asserting sub-second query response times (< 1.0s) and bounded ML fitting duration (< 10.0s).
  - `test_e2e_integration.py`: End-to-end integration test exercising the full 11-step lifecycle over live HTTP endpoints.
- **Security Boundaries**:
  - `sanitize_filename`: Filename sanitization stripping paths, null bytes, non-printable characters, and bounding lengths to 255 characters.
  - Path traversal defense: All storage lookups enforce `Path.resolve().is_relative_to(base_dir)`.
  - DuckDB sandboxing: DuckDB instances operate in-memory with `enable_external_access: False`, preventing unauthorized file system or network queries.
  - HTTP Security Headers: Injected on every response (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).
  - Request Tracing: `RequestTrackingMiddleware` injects incoming or generated UUID `X-Request-ID` into logging context and response headers.
- **Operational & Storage Limits**:
  - Storage is file-based (`LocalFileStorage`, `LocalMetadataStore`, `LocalInvestigationStore`).
  - Deployments on container platforms (Render, Fly, AWS ECS) **must** mount a persistent volume at the data directory (`/var/data/analytiq`) to prevent data loss across container recycles.
  - Concurrency control: `MAX_SIMULTANEOUS_INVESTIGATIONS` is strictly an in-process cooperative semaphore limit per backend worker, not a distributed cluster-wide lock.

---

## 5. Security & Isolation Boundaries

- **Log Sanitization**: Raw dataset rows and personally identifiable information (PII) are strictly barred from server logs.
- **Environment Isolation**: Production environments disable interactive OpenAPI/Swagger docs and enforce strict CORS white-lists.
- **Stateless Execution**: Analytical computations are bound to session scopes with clean resource teardowns.
