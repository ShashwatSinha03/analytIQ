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

---

## 6. Storage & Metadata Strategy (Sprint 1)

- **Decision**: Introduce decoupled `StorageBackend` and `MetadataStore` abstractions with local filesystem and JSON implementations (`LocalFileStorage`, `LocalMetadataStore`).
- **Context**: Datasets must be stored in raw format byte-for-byte, and their metadata and statistical profiles cataloged for retrieval.
- **Rationale**:
  - Eliminates premature external infrastructure dependencies (such as AWS S3 or Supabase PostgreSQL) during local development and testing.
  - Keeps physical storage paths completely isolated from API responses (identifying datasets strictly by generated UUID4).
  - Clean interface boundary ensures that migrating to cloud object storage (S3/GCS) or Supabase PostgreSQL requires implementing a single class without touching ingestion or profiling logic.
- **Trade-off**: Local file storage is single-instance; clustering multiple backend replicas in later phases will require cloud object storage and a shared relational metadata database.

---

## 7. Non-Mutating Profiling & Candidate Inference Strategy

- **Decision**: Treat inferred data types (such as datetime and unique identifiers) strictly as candidate annotations in the profile, without mutating the original dataset.
- **Context**: Profiling attempts to recognize dates, timestamps, IDs, and mixed types to warn users and inform downstream analysis.
- **Rationale**:
  - Automatically converting columns (e.g. casting strings to dates or integers) can cause subtle data corruption, loss of timezone details, or silent conversion of edge cases.
  - AnalytIQ's guiding principle is "analytical correctness over conversational fluency." Preserving the raw source data intact ensures full reproducibility and auditability.
- **Trade-off**: Requires analytical queries in subsequent sprints to handle type casting explicitly based on candidate annotations.

---

## 8. Statistical Conventions & Safety Auditing (Sprint 1 Audit)

- **Standard Deviation (`std`)**:
  - Employs sample standard deviation with Bessel's correction (`ddof=1`, denominator $N - 1$).
  - For $N = 1$, sample variance is mathematically undefined ($1 - 1 = 0$ in denominator), represented as `None` (not `0.0`).
  - For $N > 1$ with identical constant values, `std = 0.0`.
- **Quantiles (`q25`, `q75`, `median`)**:
  - Computed using standard linear interpolation (`method="linear"` in Pandas/NumPy).
- **Percentages**:
  - `null_percentage`: Computed as $\frac{\text{null\_count}}{\text{total\_rows}} \times 100$.
  - Categorical value frequency `percentage`: Computed relative to total valid non-null entries as $\frac{\text{count}}{\text{total\_valid}} \times 100$.
  - `duplicate_rows_percentage`: Computed as $\frac{\text{duplicate\_rows\_count}}{\text{total\_rows}} \times 100$.
- **Early Memory & Zip Bomb Defense**:
  - CSV parsing consumes chunks of 10,000 rows, aborting with `RowLimitExceededException` as soon as accumulated rows exceed `MAX_DATASET_ROWS`, preventing full-file memory allocation on oversized datasets.
  - Excel `.xlsx` archives are verified for archive entry counts ($\le 1000$), total uncompressed content ($\le 5 \times \text{MAX\_UPLOAD\_SIZE\_BYTES}$), and maximum compression ratio ($\le 100:1$) prior to decompression.
  - Transactional rollback guarantees that failed metadata writes immediately purge any files written to storage during ingestion.

---

## 9. Deterministic Query Execution & SQL Injection Defense (Sprint 2)

- **Decision**: Reject all raw client SQL; execute analytical requests exclusively via strongly validated Pydantic schemas compiled into parameterized DuckDB queries.
- **Context**: Allowing arbitrary SQL execution opens severe security vulnerabilities (file exfiltration, arbitrary code execution, denial of service) and undermines deterministic analytical contracts.
- **Rationale**:
  - The query interface accepts structured `AnalyticsRequest` payloads containing explicitly enumerated operators, aggregation functions, and validated column identifiers.
  - Column identifiers are checked against the dataset's stored profile schema before planning. Every identifier interpolated into generated SQL is safely quoted via `quote_identifier()` (escaping embedded quotes).
  - All filter values are bound via DuckDB positional parameter placeholders (`?`), neutralizing SQL injection attempts entirely.
  - DuckDB connections are instantiated in-memory (`:memory:`) with `{"enable_external_access": False}`, ensuring that even if unauthorized SQL were ever injected, DuckDB's internal sandbox prohibits local file reads, socket connections, or external function calls.
- **Trade-off**: Limits ad-hoc arbitrary SQL queries to the set of supported operators and aggregations. However, the supported 12 filter operators, 9 aggregation functions, grouping, time bucketing, and sorting cover 100% of the structured investigation requirements.

---

## 10. Statistical Correlation & Non-Causal Interpretation Policy (Sprint 2)

- **Decision**: Perform bivariate correlation analysis via SciPy and NumPy in Python memory, enforcing strict non-causal caveats and zero-variance guards.
- **Context**: Data analysts and automated systems frequently misinterpret correlation as causation or encounter crashes/NaNs when evaluating zero-variance constant columns.
- **Rationale**:
  - Pearson correlation ($r$) measures linear association, while Spearman rank correlation ($\rho$) captures monotonic non-linear relationships. Both report exact two-sided $p$-values.
  - Covariance employs sample-based scaling ($N - 1$, `ddof=1`), maintaining mathematical consistency with sample standard deviation.
  - Zero-variance detection: If either variable has zero variance or $N < 2$, correlation is undefined. Rather than raising unhandled exceptions or returning misleading zeros, the engine safely sets coefficients and $p$-values to `None` and records a descriptive warning.
  - Causality Warning: Every correlation result automatically generates a cautious interpretation statement explicitly reminding users that correlation does not establish causality, and unmeasured confounders may account for observed associations.
- **Trade-off**: Requires extracting the paired columns into memory via DuckDB arrow/numpy arrays rather than relying solely on database SQL functions, but enables rich SciPy hypothesis testing ($p$-values) and custom statistical safeguards.

---

## 11. Time-Series Date Truncation & Defensive Type Casting (Sprint 2)

- **Decision**: Use `try_cast(col AS TIMESTAMP)` combined with `date_trunc(interval, ...)` and `strftime(...)` for time-based groupings.
- **Context**: Date columns in user-uploaded CSVs and Excel files frequently contain inconsistent string formats or null entries that can fail strict SQL casting.
- **Rationale**:
  - `try_cast` returns `NULL` for unparseable date values instead of halting query execution with an exception.
  - `strftime('%Y-%m', date_trunc('month', ...))` produces standardized ISO-like bucket strings (`YYYY-MM-DD`, `YYYY-MM`, etc.) that are cleanly serializable in JSON responses and directly consumable by frontend charting libraries.
  - For weekly grouping, uses ISO 8601 week formatting (`%G-W%V`) to correctly assign weeks across year boundaries.
  - For quarterly grouping, constructs `strftime('%Y') || '-Q' || quarter(...)` because DuckDB strftime lacks a native `%Q` format specifier.
- **Trade-off**: Completely invalid date values are silently grouped into the `NULL` bucket rather than causing an error, but this is reported to the user through null-value counts and existing profiling warnings.

---

## 12. Query Execution Timeout Strategy & Interruption (Sprint 2 Closure)

- **Decision**: Enforce execution limits via Python `threading.Timer` watchdog invoking DuckDB's native `connection.interrupt()` API.
- **Context**: DuckDB does not support Postgres-style `SET statement_timeout = ...` configuration in its embedded engine. An unconstrained analytical query (e.g. Cartesian product or massive aggregation) could hang backend worker threads indefinitely.
- **Rationale**:
  - `connection.interrupt()` is thread-safe in DuckDB; it interrupts C++ execution threads without crashing the host Python process.
  - When interrupted, DuckDB halts pipeline processing and raises `duckdb.InterruptException`.
  - The watchdog timer is started immediately before SQL execution and cancelled in a `finally` block on completion.
  - The interruption is mapped to `QueryTimeoutException` (HTTP 504 Gateway Timeout), ensuring predictable REST error contracts.
  - Connection lifecycle is strictly scoped per request (`load_duckdb_session()`); closing the connection on timeout guarantees that unconsumed memory buffers are discarded and subsequent queries cannot be polluted.
- **Limitation & Guarantee**:
  - *Guarantee*: Long-running vectorized DuckDB query execution is hard-stopped at the configured duration.
  - *Limitation*: Heavy initial file decompression (e.g., reading a massive Excel workbook into Pandas before DuckDB registration) occurs before the DuckDB connection is established. Decompression is guarded by Sprint 1 size and zip-bomb limits, not by this query timeout.

---

## 13. Group-Wise Window Ranking Architecture (Sprint 2 Closure)

- **Decision**: Implement group-wise top-N ranking using DuckDB window functions (`ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`) inside a Common Table Expression (CTE).
- **Context**: Common analytical questions such as "top 5 products by revenue for each month" cannot be solved by global `ORDER BY ... LIMIT N`.
- **Rationale**:
  - A CTE computes either base rows or aggregated metrics, and an outer CTE layer evaluates `{rank_func}() OVER (PARTITION BY ... ORDER BY ... DESC)`.
  - The final query filters `WHERE rank <= top_n`, guaranteeing top-N results within each group partition.
  - Supports configurable tie-handling strategies:
    - `dense_rank` (default): Tied values share the same rank without skipping subsequent ranks (1, 1, 2).
    - `rank`: Tied values share the same rank with gaps following (1, 1, 3).
    - `row_number`: Strictly unique sequential integer ranking (1, 2, 3), ensuring rigid group row counts.
  - The rank column can be included in or excluded from the final projection via `* EXCLUDE ("rank")`.
- **Trade-off**: Slightly more complex SQL generation, but fully contained within the existing `QueryPlanner` and `QueryBuilder` pipeline without requiring post-processing in Python memory.

---

## 14. ML Preprocessing & Feature Hygiene Strategy (Sprint 3)

- **Decision**: Centralize all data preparation inside `MLPreprocessor`, preventing feature explosion, identifier leakage, and silent row discarding.
- **Context**: Unsupervised ML models (Isolation Forest, K-Means, DBSCAN) are fragile when exposed to candidate identifiers, extreme non-finite values, zero-variance columns, or hundreds of one-hot encoded dummy variables.
- **Rationale**:
  - Automatic feature selection strictly rejects candidate identifiers and high-cardinality categoricals (> 30 unique categories) to eliminate noise and prevent geometric distortion.
  - Rows are not silently deleted: both `initial_rows`, `processed_rows`, and `dropped_rows` are tracked and reported in `PreprocessingSummary`.
  - Non-finite numbers ($\pm\infty$) are mapped to NaN and imputed using median or mean according to the configured `MissingValueStrategy`.
  - One-hot encoding is capped at `ML_MAX_ENCODED_DIMENSIONS = 100` to prevent memory exhaustion on categorical features.
  - Original row indices (`_analytiq_orig_idx`) are preserved through all transformations, ensuring ML anomalies and cluster labels map directly back to source dataset records.
- **Trade-off**: Drops high-cardinality text columns rather than applying embedding or hashing vectorization, but maintains deterministic explainability and memory safety.

---

## 15. Dual-Model Anomaly Detection & Non-Causal Attribution Policy (Sprint 3)

- **Decision**: Provide both tree-based multivariate isolation (Isolation Forest) and univariate robust statistical dispersion (Median Absolute Deviation / Robust Z-Score), with strict non-causal explanation semantics.
- **Context**: Users need both multivariate anomaly detection (subtle combination of normal-looking feature values that together are abnormal) and direct univariate thresholding, while avoiding the trap of confusing statistical outlier status with fraud or errors.
- **Rationale**:
  - `IsolationForest` predicts tree isolation depth, providing robust multivariate outlier scores.
  - `Robust Z-Score` uses median and MAD ($0.6745 \times |x - \text{median}| / \text{MAD}$), which are resistant to extreme outliers that distort mean/std.
  - Feature explanation heuristic: for flagged anomalies, robust Z-scores are computed for individual features to highlight which dimensions contributed highest deviation, explicitly documented as "supporting indicators, not model attribution".
  - System warnings explicitly clarify that flagged anomalies are unusual observations relative to empirical distributions, not verified errors.
- **Trade-off**: Isolation Forest scores are non-linear; the robust Z-score heuristic provides intuitive feature indicators but is not an exact Shapley value decomposition.

---

## 16. Clustering Algorithms & Bounded Metric Evaluation (Sprint 3)

- **Decision**: Support K-Means (centroid-based) and DBSCAN (density-based), paired with Silhouette, Davies-Bouldin, and Calinski-Harabasz metrics calculated over bounded subsamples.
- **Context**: Different datasets require different geometric clustering models (convex vs non-convex/noise-tolerant), and evaluating clustering quality can scale quadratically ($O(N^2)$ for Silhouette).
- **Rationale**:
  - K-Means cluster centers are inverse-transformed back to the original feature scale using the fitted scaler, providing interpretable centroid values in original units.
  - DBSCAN isolates noise points into cluster `-1`, preventing outliers from polluting cluster centroids.
  - Evaluation metric safety: mathematical prerequisites are strictly checked. If $k < 2$, all points are noise, or $N < 3$, metrics are marked unavailable with explanatory notes rather than throwing exceptions or returning NaN.
  - Subsampling: datasets exceeding `ML_EVALUATION_MAX_SAMPLES = 5000` are evaluated using a deterministic representative sample ($RNG=42$), keeping response latency sub-second.
- **Trade-off**: DBSCAN requires parameter tuning (`eps` and `min_samples`); the API provides clear guidance that scaling and eps significantly alter density boundaries.

---

## 17. Separation of AI Planning from Deterministic Execution (Sprint 4)

- **Decision**: The LLM planning layer is strictly decoupled from analytical and ML execution engines. The planning endpoint compiles and validates plans without executing them (`execution_status = "not_executed"`).
- **Context**: Autonomous LLM execution creates risks of resource exhaustion, non-deterministic side-effects, and code injection vulnerabilities.
- **Rationale**:
  - The LLM acts exclusively as a semantic translator and plan compiler, converting natural language questions into structured `InvestigationPlan` specifications.
  - Multi-step orchestration and execution are reserved for Sprint 5.
  - Users and downstream consumers can inspect, review, or modify the generated plan before execution.
- **Trade-off**: Users do not immediately receive numeric answers in this sprint; however, plan predictability and safety are mathematically guaranteed.

---

## 18. Prompt Engineering & Zero-Code Injection Policy (Sprint 4)

- **Decision**: Prompts strictly prohibit generating executable SQL, Python, or shell code. All planning outputs must adhere to structured JSON contracts containing only pre-approved analytical operation types.
- **Context**: Allowing an LLM to generate raw SQL or Python exposes the platform to SQL injection, arbitrary code execution, and data corruption.
- **Rationale**:
  - System prompts enforce strict constraints: the LLM must only output structured parameters for existing analytical operations (`aggregate`, `filter`, `time_series`, `compare`, `correlate`, `rank`, `detect_anomalies`, `cluster`).
  - Target execution engines are constrained to an explicit whitelist (`duckdb`, `scikit-learn`, `scipy`).
  - The deterministic `PlanValidator` scans questions, descriptions, assumptions, and parameters against a compiled regex library of forbidden SQL and Python primitives (`SELECT`, `INSERT`, `DROP`, `UNION`, `import`, `eval`, `exec`). Any matches immediately fail validation.
- **Trade-off**: The platform cannot execute ad-hoc custom Python functions, but is immune to code-injection exploits.

---

## 19. Bounded Dataset Context Strategy (Sprint 4)

- **Decision**: The LLM is provided only with concise metadata summaries from the dataset profiling report, never raw data rows.
- **Context**: Sending full datasets or raw records to an LLM wastes tokens, exceeds model context windows, risks data privacy leaks, and slows down inference.
- **Rationale**:
  - `DatasetContextBuilder` compiles a compact summary: dataset dimensions, column names, inferred analytical types, null percentages, candidate roles (metric, date, dimension, identifier), and small statistical bounds (min, max, mean, top 3 categorical values).
  - Context size is strictly capped by `LLM_CONTEXT_MAX_COLUMNS = 50`.
  - Profiling summaries give the LLM all information necessary to map columns and understand distributions without raw row ingestion.
- **Trade-off**: The LLM cannot perform row-level textual nuance inspection, but operates with sub-second context generation and low token consumption.

---

## 20. Semantic Column Mapping & Ambiguity Discipline (Sprint 4)

- **Decision**: Column mapping prioritizes deterministic exact matches and normalized synonyms, strictly prevents hallucinated columns, and forces clarification when user terms are ambiguous.
- **Context**: Users ask questions with colloquial terms (e.g. "sales" instead of "revenue", "user" instead of "customer_id", or "growth" without specifying whether revenue or volume is intended).
- **Rationale**:
  - `SemanticMapper` resolves exact matches, normalized snake_case variations, and analytical domain synonyms.
  - Anti-hallucination guarantee: Every mapped column is validated against the physical dataset schema. If an LLM proposes a column not present in the dataset, it is discarded (`mapped_column = None`).
  - When a term is ambiguous (e.g. "customer" matching both `customer_id` and `customer_signup_date`), the system flags `is_ambiguous = True`, sets `requires_clarification = True`, and returns candidate interpretations with a focused clarification question.
  - When clarification is needed, the planner returns immediately, avoiding wasteful secondary LLM planning calls.
- **Trade-off**: Vague questions require an interactive clarification step rather than the system making arbitrary assumptions, ensuring analytical correctness over blind guesswork.

---

## 21. Column Mapping Consistency & Provenance Guarantee (Sprint 4 Closure)

- **Decision**: Every column referenced in analytical step parameters, filters, groupings, and ML features must possess an explicit, validated entry in `mapped_metrics` or `mapped_dimensions`.
- **Context**: LLM-generated execution steps could potentially reference columns that were never mapped from the user's natural language question, creating a disconnect between user intent and execution steps.
- **Rationale**:
  - The planner traces every referenced column across all execution steps.
  - Valid columns introduced in execution steps are registered in `mapped_metrics` or `mapped_dimensions` with full provenance tracking.
  - Any reference to an unmapped or nonexistent column triggers an immediate validation failure (`PlanValidationResult(valid=False)`).
  - Guarantees 100% bidirectional traceability between user intent and executed operations.
- **Trade-off**: Plans must be fully explicit about all column dependencies, preventing implicit or undeclared column access.

---

## 22. Categorized Assumption Discipline & Temporal Disambiguation (Sprint 4 Closure)

- **Decision**: Analytical assumptions are strictly typed into `verified` (dataset metadata facts), `inferred` (deduced from single-year or contextual evidence), and `unverified` (unspecified parameters such as timezone offsets). Month references without an explicit year trigger interactive clarification if multiple calendar years exist.
- **Context**: LLMs tend to invent facts (e.g. declaring "data is in UTC" or inventing a year for "September") when time references are underspecified.
- **Rationale**:
  - `PlanAssumption` provides typed classification (`verified`, `inferred`, `unverified`) with supporting evidence.
  - When a user asks about a month without specifying a year, the planner checks dataset coverage. If multiple years exist, it halts execution and issues a structured clarification request.
  - If a single year is present, the year is inferred with an explicit `inferred` assumption.
  - Timezone omissions are explicitly flagged as `unverified` assumptions rather than invented truths.
- **Trade-off**: Increases interactive clarification for multi-year queries, preventing inaccurate cross-year comparisons.

---

## 23. Autonomous Investigation Lifecycle & DAG State Machine (Sprint 5)

- **Decision**: Orchestrate multi-step investigations as state machines (`pending` -> `planning` -> `validating` -> `running` -> `completed` / `partially_completed` / `failed` / `cancelled`) driven by an explicit directed acyclic graph (DAG) dependency resolver.
- **Context**: Executing structured multi-step investigation plans requires handling complex step interdependencies, failure cascades, and lifecycle traceability.
- **Rationale**:
  - `DependencyResolver` performs cycle detection (DFS with cycle path extraction) and topological sorting to guarantee step execution order.
  - Failure isolation: If an intermediate step fails, downstream steps that explicitly depend on it are safely marked `skipped`, while independent branches continue executing.
  - The investigation completes with `status = "partially_completed"`, preserving all completed evidence and findings rather than discarding the entire run.
- **Trade-off**: Requires dependency declarations on each step (`depends_on`), preventing dynamic, unconstrained step generation during runtime.

---

## 24. Deterministic Evidence Provenance & Memory-Bounded Storage (Sprint 5)

- **Decision**: All findings must trace directly to structured `EvidenceRecord` items emitted by underlying computational engines, with evidence rows bounded to `MAX_EVIDENCE_ROWS = 50`.
- **Context**: LLM agent investigations frequently hallucinate metrics or consume excessive memory when buffering large intermediate data tables.
- **Rationale**:
  - `EvidenceCollector` extracts evidence directly from typed engine responses (`AnalyticsResponse`, `AnomalyDetectionResponse`, `ClusteringResponse`), recording engine type, formula, parameters, referenced columns, and sample size.
  - Raw result rows are capped at 50 records per evidence item to guarantee bounded memory usage even when analyzing multi-million row datasets.
  - Context passing between steps is limited to compact summary statistics via `ExecutionContextManager`.
- **Trade-off**: Downstream steps cannot perform arbitrary full-table scans on raw intermediate dataframes in memory without querying the source engine.

---

## 25. Independent Mathematical & Non-Causal Verification (Sprint 5)

- **Decision**: Finding assertions are independently audited and verified by `FindingVerifier` using strict mathematical recalculation and causal language scanning.
- **Context**: AI-generated findings often misstate percentages, hallucinate numbers, or claim causal relationships from purely observational or correlational data.
- **Rationale**:
  - Mathematical integrity: Cited percentages and differences are independently recalculated against supporting evidence data. Mismatches greater than $\pm 0.01\%$ result in a `rejected` verification status.
  - Non-causal discipline: Finding text is scanned for causal assertion keywords ("cause", "caused", "leads to", "drove"). Any correlation or unsupervised clustering finding using causal phrasing is downgraded from `verified` to `partially_verified` and annotated with explicit non-causal warnings.
  - Missing evidence detection: Any finding lacking supporting evidence IDs is marked `unverified`.
- **Trade-off**: Rejects speculative interpretations, prioritizing scientific correctness over persuasive narratives.

---

## 26. Deterministic Report Generation with LLM Offline Fallback (Sprint 5)

- **Decision**: The investigation report builder guarantees 100% deterministic report generation offline, using LLM (Groq) strictly as an optional narrative summarizer.
- **Context**: Investigations must succeed in air-gapped environments, during API outages, or when LLM API keys are unconfigured.
- **Rationale**:
  - `ReportBuilder` generates a complete, structured investigation report containing executive summary, key findings, evidence provenance, answered/unanswered questions, and actionable recommendations.
  - If Groq is reachable and enabled, it synthesizes an executive summary strictly grounded in the verified findings.
  - If Groq is unavailable, disabled, or fails to parse, `ReportBuilder` falls back immediately to a deterministic templated executive summary. All metrics, findings, and evidence remain identical.
- **Trade-off**: Offline executive summaries are concise and templated, but 100% reliable and zero-latency.

---

## 27. LLM Report Narrative Verification: Heuristic Safety Filter vs. Semantic Proof (Sprint 5 Final)

- **Decision**: `NarrativeValidator` is implemented and documented as a heuristic safety filter, NOT a formal semantic correctness proof. The deterministic templated report is preserved as the trusted, verifiable reporting path.
- **Context**: LLM narratives can be persuasive while subtly misrepresenting data. Regex and token matching can catch obvious errors (invented numbers, altered percentages, blatant trend reversals, explicit causal keywords), but cannot guarantee that every qualitative clause or semantic nuance in open-ended natural language is strictly supported by evidence.
- **Rationale**:
  - The system does not claim that LLM-generated narratives are mathematically proven or "fully verified".
  - `NarrativeValidator` acts as a defensive guardrail:
    1. Finding eligibility checking: Only `verified` and `partially_verified` findings can be referenced.
    2. Exact numerical token matching: Whitelists only numerical values present in referenced finding titles and descriptions.
    3. Expanded causal formulation detection: Rejects diverse causal patterns (`caused`, `drove`, `led to`, `resulted in`, `due to`, `triggers`, `explains`, `responsible for`, `determines`).
    4. Speculative explanation filtering: Blocks conjecture patterns (`likely due to`, `probably because`, `might be explained by`, `suggests a strategy of`).
    5. Directional trend alignment: Compares vocabulary polarities to block trend reversals.
  - If any check fails, the narrative is discarded and replaced with the deterministic templated executive summary.
- **Trade-off**: Protects reports from obvious LLM hallucinations while maintaining engineering integrity regarding the limits of NLP verification.

---

## 28. Resource Governance: Per-Process Limits vs. Distributed State (Sprint 5 Final)

- **Decision**: Concurrency limits (`MAX_SIMULTANEOUS_INVESTIGATIONS = 5`) are explicitly scoped as **per-process** in-memory limits, not deployment-wide or distributed guarantees across multiple processes or cluster nodes.
- **Context**: AnalytIQ maintains a modular monolith architecture without Redis, Celery, or external distributed coordination services.
- **Rationale**:
  - **Per-Process Concurrency Limit**: Enforced via in-process `threading.Lock` within the single Python process. It prevents thread starvation within a single worker instance, but does not provide distributed rate-limiting across multi-worker Gunicorn/Uvicorn setups or multi-container Kubernetes pods.
  - **Hard Limit — Step Count**: `MAX_INVESTIGATION_STEPS = 10`. Enforced upfront by `PlanValidator` and orchestrator before any computation starts.
  - **Hard Limit — DuckDB Execution**: In-process DuckDB queries are interrupted via `connection.interrupt()` by a dedicated watchdog timer thread (`duckdb_timeout_watchdog`).
  - **Cooperative Deadline — Investigation Duration (`MAX_INVESTIGATION_DURATION_SECONDS = 120.0`)**: Measured using a monotonic clock (`time.monotonic()`). Checks remaining time before beginning each step and immediately post-step. If the cooperative deadline is reached, subsequent steps are safely skipped with an explicit notice citing actual elapsed time. The system never claims an investigation terminated at exactly 120s if an in-flight operation ran past that mark.
  - **Cancellation Scope**: In the synchronous architecture, background task cancellation is explicitly documented as unsupported. The system never reports a status as `cancelled` without genuine preemption.
- **Trade-off**: Simple, self-contained architecture with zero external infrastructure dependencies; distributed rate limiting would require an external key-value store (e.g. Redis).

---

## 29. Frontend Architecture: Next.js 15 App Router & Unslop Design System (Sprint 6)

- **Decision**: The user interface is built on Next.js 15 using React 19, TypeScript, Tailwind CSS, and strict adherence to the `unslop` design principles (graphite surfaces, quiet chrome, restrained accents, zero purple gradient bloat).
- **Context**: Data investigation platforms require clarity, high information density, and statistical seriousness rather than decorative consumer AI chatbot aesthetics.
- **Rationale**:
  - **Sub-View Separation**: Clean separation of analytical concerns into dedicated workspaces: Dataset Overview, Data Explorer, Deterministic Analytics, Machine Learning Engine, and AI Investigation.
  - **Bounded Rendering**: Dataset raw previews are strictly paginated with explicit offset/limit controls (`/api/v1/datasets/{id}/preview`). Raw datasets are never dumped into browser memory.
  - **Traceability in UI**:
    - Column mapping traceability is surfaced directly in the planning preview (user term $\to$ physical dataset column).
    - Finding cards explicitly display verification status badges (`verified`, `partially_verified`) and clickable evidence IDs linking to the evidence provenance table.
    - Non-causal warnings and statistical notices are given prominent, unmissable callout treatment.
  - **Zero Fake Animations**: Execution state reflects synchronous HTTP API calls without synthetic streaming delays or deceptive progress bars.
- **Trade-off**: Relies on synchronous API responses for investigations; real-time background progress streaming is deferred to future asynchronous worker architectures.

---

## 30. Deployment Readiness: Persistent Disks vs. Ephemeral Cloud Storage (Sprint 7)

- **Decision**: Production deployments on container-based PaaS (Render, Railway, Fly.io, AWS ECS) **require a mounted persistent volume** for dataset storage, metadata, and investigation outputs.
- **Context**: AnalytIQ's architecture relies on local file storage (`LocalFileStorage`, `LocalMetadataStore`, `LocalInvestigationStore`) rather than an external object store (S3) or managed database. In containerized environments, the root filesystem is ephemeral and wiped across redeployments, restarts, and horizontal auto-scaling events.
- **Rationale**:
  - Mounting a persistent disk (e.g. at `/var/data/analytiq`) allows the simple, high-performance file-based storage architecture to remain completely reliable in production without rewriting the storage tier for S3/Blob storage.
  - Render blueprint (`render.yaml`) declares an explicit 10GB persistent disk at `/var/data/analytiq`.
  - Ingestion, metadata, and investigation paths are configurable via environment variables (`DATA_STORAGE_DIR`, `METADATA_STORAGE_DIR`, `INVESTIGATION_STORAGE_DIR`).
- **Trade-off**: Multi-node horizontal scaling is constrained because persistent volumes are generally single-instance read-write. For true multi-node horizontal scale, an object store (S3/GCS) + managed PostgreSQL backend would be required. For single-instance production tiers, persistent disk is dramatically simpler and faster.

---

## 31. Security Hardening & Threat Model (Sprint 7)

- **Decision**: Implement defense-in-depth across upload validation, filename sanitization, path traversal, SQL injection, and HTTP transport headers.
- **Context**: Tabular analytical platforms handle arbitrary user-submitted files and natural language queries, creating risks of path traversal, zip bombs, malicious formulas, and in-process SQL breakouts.
- **Rationale**:
  - **Filename Sanitization**: Upload filenames are scrubbed of path characters (`/`, `\`), null bytes (`\0`), and non-printable control characters, with length restricted to 255 chars. Files are saved on disk with server-generated UUID identifiers, making filesystem path manipulation impossible.
  - **Path Traversal Defense**: All file access checks `Path.resolve().is_relative_to(base_dir)`.
  - **DuckDB Sandboxing**: DuckDB instances run strictly in-memory with `enable_external_access: False`. SQL queries cannot read or write arbitrary host files or establish network sockets.
  - **Security Headers**: Standard defense headers injected via `RequestTrackingMiddleware` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).
  - **Request ID Tracing**: Unique `X-Request-ID` attached to context variables and injected into structured logs for auditability.
- **Trade-off**: Restricts advanced DuckDB features (like reading remote Parquet files directly from S3 via DuckDB SQL), but completely isolates the host machine from data exfiltration or arbitrary file access.

