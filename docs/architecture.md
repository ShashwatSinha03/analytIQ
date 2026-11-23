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

### 4.3 Future Analytical Pipeline (Sprints 3–5)
1. **Machine Learning & Anomaly Detection (Sprint 3)**
   - Unsupervised outlier scoring (Isolation Forests, Local Outlier Factor).
   - Dimensionality reduction and clustering (PCA, UMAP, DBSCAN).
2. **AI Reasoning Boundary (Sprint 4)**
   - Natural language query -> validated analytical execution plan.
   - Groq API integration via provider abstraction.
3. **Investigation & Evidence Synthesis (Sprint 5)**
   - Evidence verification, automated hypothesis synthesis, and reproducible reports.

---

## 5. Security & Isolation Boundaries

- **Log Sanitization**: Raw dataset rows and personally identifiable information (PII) are strictly barred from server logs.
- **Environment Isolation**: Production environments disable interactive OpenAPI/Swagger docs and enforce strict CORS white-lists.
- **Stateless Execution**: Analytical computations are bound to session scopes with clean resource teardowns.
