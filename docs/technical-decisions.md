# AnalytIQ — Technical Decisions & Architecture Trade-offs

## 1. Architectural Style: Modular Monolith vs. Microservices

- **Decision**: Adopt a modular monolith backend architecture within a unified repository.
- **Context**: AnalytIQ coordinates data ingestion, vectorized SQL (DuckDB), scientific algorithms (SciPy/scikit-learn), and LLM reasoning.
- **Rationale**:
  - Microservices introduce operational overhead (distributed tracing, network serialization of large datasets, network latency, deployment complexity) without architectural necessity at this stage.
  - A modular monolith allows in-memory pointer sharing (via Arrow/DuckDB) between ingestion, analytics, and ML modules, maximizing performance.
  - Clear domain boundaries (`ingestion/`, `analytics/`, `ml/`, `investigation/`, `llm/`) make extraction to independent services trivial if scaling bottlenecks emerge in later phases.
- **Trade-off**: Requires strict discipline to avoid circular dependencies between internal domain packages.

---

## 2. In-Process Analytical Engine: DuckDB vs. Traditional RDBMS / Spark

- **Decision**: Select DuckDB as the primary analytical calculation engine for structured tabular data.
- **Context**: The platform needs to perform rapid aggregations, filtering, joins, and statistical profiling on datasets ranging from small tables to millions of rows.
- **Rationale**:
  - DuckDB is an embedded columnar database engine requiring zero external server setup, eliminating database management overhead.
  - Columnar vectorized execution provides sub-second execution times for analytical OLAP workloads.
  - Zero-copy integration with Pandas DataFrames and Apache Arrow enables seamless transitions to Python's ML ecosystem (SciPy, Scikit-learn).
- **Trade-off**: DuckDB is single-node/in-process. Massive multi-terabyte distributed datasets would require Spark or ClickHouse, but for single-node data investigation workflows, DuckDB is radically faster and simpler.

---

## 3. Frontend Architecture: Next.js 15 App Router

- **Decision**: Next.js 15 with React 19, TypeScript, and Tailwind CSS.
- **Context**: Target deployment platform is Vercel; client requires modern responsive UI and streaming capabilities.
- **Rationale**:
  - Modern React Server Components (RSC) and App Router provide fast page loads and minimal client bundles.
  - TypeScript enforces strict end-to-end contracts between frontend DTOs and backend FastAPI schemas.
  - Tailwind CSS enables rapid styling without CSS runtime overhead.
- **Trade-off**: Build toolchain requires Node.js runtime and careful separation of client vs. server components (`"use client"`).

---

## 4. AI Provider Strategy: Groq with Provider Abstraction

- **Decision**: Initial integration targets Groq API using a generic provider abstraction interface.
- **Context**: Natural language reasoning and hypothesis generation in data exploration require low-latency LLM responses.
- **Rationale**:
  - Groq's LPU hardware delivers ultra-low latency token generation, critical for conversational and exploratory analytical interactions.
  - Abstracting the provider interface ensures zero vendor lock-in; swapping or routing between Groq, Anthropic, or OpenAI requires no changes to core analytical workflows.
- **Trade-off**: Advanced agentic orchestrations (planned for Sprint 4 via LangGraph) will be bound by model context length and tool-calling fidelity.

---

## 5. Security & Observability Decisions

- **Logging Rules**: Strict prohibition of raw dataset dumps or PII in logs; logs capture schema shapes, query latency, and error codes only.
- **Exception Sanitization**: FastAPI exception handlers convert internal server errors into sanitized JSON responses, masking stack traces from API consumers while logging full traces internally.
- **Environment Management**: Pydantic Settings (`pydantic-settings`) validates all configuration at boot time, preventing the application from running in an invalid state.
