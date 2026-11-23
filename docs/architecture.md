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

### 4.2 Future Analytical Pipeline (Sprints 2–5)
1. **Analytical Engine & Hypothesis Testing (Sprint 2)**
   - Ingest cataloged datasets into DuckDB virtual tables.
   - Vectorized aggregations and parametric/non-parametric tests (t-test, Mann-Whitney U, ANOVA, Chi-Square).
2. **Machine Learning & Anomaly Detection (Sprint 3)**
   - Unsupervised outlier scoring (Isolation Forests, Local Outlier Factor).
   - Dimensionality reduction and clustering (PCA, UMAP, DBSCAN).
3. **AI Reasoning Boundary (Sprint 4)**
   - Natural language query -> validated analytical execution plan.
   - Groq API integration via provider abstraction.
4. **Investigation & Evidence Synthesis (Sprint 5)**
   - Evidence verification, automated hypothesis synthesis, and reproducible reports.

---

## 5. Security & Isolation Boundaries

- **Log Sanitization**: Raw dataset rows and personally identifiable information (PII) are strictly barred from server logs.
- **Environment Isolation**: Production environments disable interactive OpenAPI/Swagger docs and enforce strict CORS white-lists.
- **Stateless Execution**: Analytical computations are bound to session scopes with clean resource teardowns.
