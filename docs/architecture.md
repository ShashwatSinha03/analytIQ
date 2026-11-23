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

## 4. Planned Analytical Pipeline (Sprints 1–5)

1. **Ingestion & Profiling (Sprint 1)**
   - Upload CSV / Parquet / JSON.
   - Infer strict column types, compute missingness, distributions, and cardinality.
   - Ingest into DuckDB virtual tables.

2. **Analytical Engine & Hypothesis Testing (Sprint 2)**
   - Execute vectorized aggregations using DuckDB.
   - Run parametric and non-parametric tests (t-test, Mann-Whitney U, ANOVA, Chi-Square).
   - Ensure null hypotheses and p-values are programmatically verified.

3. **Machine Learning & Anomaly Detection (Sprint 3)**
   - Unsupervised outlier scoring (Isolation Forests, Local Outlier Factor).
   - Dimensionality reduction and clustering (PCA, UMAP, DBSCAN).

4. **AI Reasoning Boundary (Sprint 4)**
   - Natural language query -> validated analytical execution plan.
   - Strict sandbox: The LLM does NOT execute arbitrary Python in production; it generates structured analytical plans validated against schema constraints.
   - Groq API used as initial ultra-fast inference provider behind a generic interface.

5. **Investigation & Evidence Synthesis (Sprint 5)**
   - Synthesize evidence items into structured analytical findings with provenance citations.

---

## 5. Security & Isolation Boundaries

- **Log Sanitization**: Raw dataset rows and personally identifiable information (PII) are strictly barred from server logs.
- **Environment Isolation**: Production environments disable interactive OpenAPI/Swagger docs and enforce strict CORS white-lists.
- **Stateless Execution**: Analytical computations are bound to session scopes with clean resource teardowns.
