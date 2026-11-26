# AnalytIQ — AI-Powered Data Investigation Platform

AnalytIQ is an AI-powered data investigation platform designed for structured data exploration, hypothesis testing, anomaly detection, and evidence-backed analytical reasoning.

Unlike surface-level conversational bots, AnalytIQ prioritises **analytical correctness and reproducible statistical proof** over conversational fluency.

---

## 1. Technology Stack

- **Frontend**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide Icons.
- **Backend**: Python 3.12+, FastAPI, Pydantic v2, Pydantic Settings, Uvicorn.
- **Data & Analytics Foundation**: Pandas, NumPy, DuckDB, SciPy, Scikit-learn.
- **Deployment Targets**: Frontend on Vercel, Backend on Render.

---

## 2. Project Structure

```
analytIQ/
|-- frontend/                 # Next.js 15 App Router Frontend
|   |-- app/                  # Layout, page, globals.css
|   |-- components/           # UI components (e.g., SystemStatus)
|   |-- hooks/                # Custom React hooks (e.g., useHealthCheck)
|   |-- lib/                  # Centralized API client & utilities
|   |-- types/                # TypeScript interface contracts
|   |-- package.json
|   |-- tsconfig.json
|   |-- tailwind.config.ts
|   |-- .env.example
|
|-- backend/                  # FastAPI Modular Monolith Backend
|   |-- app/
|   |   |-- api/              # API router and versioned endpoints
|   |   |-- core/             # Configuration, logging, exception handlers
|   |   |-- schemas/          # Pydantic request/response schemas
|   |   |-- services/         # Shared business logic (Sprint 1+)
|   |   |-- ingestion/        # Dataset ingestion & profiling (Sprint 1+)
|   |   |-- analytics/        # DuckDB & SciPy statistical engine (Sprint 2+)
|   |   |-- ml/               # Outlier scoring & ML models (Sprint 3+)
|   |   |-- investigation/    # Hypothesis & evidence engine (Sprint 4+)
|   |   |-- llm/              # Provider abstraction & Groq client (Sprint 4+)
|   |   |-- main.py           # Application entry point
|   |-- tests/                # Automated pytest suite
|   |-- requirements.txt
|   |-- .env.example
|
|-- docs/
|   |-- architecture.md       # High-level system architecture
|   |-- technical-decisions.md# Architecture rationale & trade-offs
|
|-- .gitignore
|-- .env.example
|-- README.md
```

---

## 3. Prerequisites

- **Node.js**: v20+ (tested on Node v26.4.0)
- **Python**: v3.12+ (tested on Python 3.12.16)
- **npm** or equivalent package manager

---

## 4. Quick Start & Installation

### 4.1 Backend Setup

1. Navigate to the backend directory and activate/create a virtual environment:
   ```bash
   cd backend
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

2. Install backend dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Setup environment configuration:
   ```bash
   cp .env.example .env
   ```

4. Start the backend development server:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   The backend API will be available at `http://localhost:8000`.
   Interactive OpenAPI documentation is hosted at `http://localhost:8000/api/v1/docs`.

### 4.2 Frontend Setup

1. Open a new terminal and navigate to the frontend directory:
   ```bash
   cd frontend
   npm install
   ```

2. Setup environment configuration:
   ```bash
   cp .env.example .env.local
   ```

3. Start the Next.js development server:
   ```bash
   npm run dev
   ```
   The application workspace will be available at `http://localhost:3000`.

---

## 5. Verification & Testing

### 5.1 Run Backend Tests
Run the pytest suite to verify application startup, configuration validation, and the health endpoint:
```bash
cd backend
source .venv/bin/activate
pytest -v tests/
```

### 5.2 Test Frontend Build
Verify that the Next.js TypeScript compilation and production build succeed:
```bash
cd frontend
npm run build
```

### 5.3 Health Endpoint Verification
Verify backend health directly via curl:
```bash
curl -s http://localhost:8000/api/v1/health | jq .
```
Expected response:
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-11-23T12:55:00.000000+00:00",
  "services": {
    "api": "operational",
    "analytics_engine": "standby"
  }
}
```

### 5.4 Dataset Ingestion & Profiling Verification
Upload and profile a dataset via curl:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/upload \
  -F "file=@sample.csv" | jq .
```

List cataloged datasets:
```bash
curl -s http://localhost:8000/api/v1/datasets | jq .
```

Retrieve dataset details and profile:
```bash
curl -s http://localhost:8000/api/v1/datasets/<DATASET_ID> | jq .
```

Delete a dataset:
```bash
curl -X DELETE http://localhost:8000/api/v1/datasets/<DATASET_ID> | jq .
```

### 5.5 Deterministic Analytical Operations (Sprint 2)
Inspect dataset column schema and types:
```bash
curl -s http://localhost:8000/api/v1/datasets/<DATASET_ID>/schema | jq .
```

Preview raw dataset rows:
```bash
curl -s "http://localhost:8000/api/v1/datasets/<DATASET_ID>/preview?limit=10" | jq .
```

Execute a structured analytical aggregation and filter query:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "group_by": ["department"],
    "aggregations": [
      {"column": "salary", "function": "average", "alias": "avg_salary"},
      {"column": "salary", "function": "count", "alias": "headcount"}
    ],
    "filters": [
      {"column": "salary", "operator": "greater_than", "value": 50000}
    ],
    "sort_by": [
      {"column": "avg_salary", "direction": "desc"}
    ],
    "limit": 10
  }' | jq .
```

Execute group-wise window ranking (e.g., top 3 product categories by revenue for each month):
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "time_dimension": {
      "column": "order_date",
      "interval": "monthly",
      "alias": "month"
    },
    "group_by": ["category"],
    "aggregations": [
      {"column": "revenue", "function": "sum", "alias": "total_revenue"}
    ],
    "group_ranking": {
      "partition_by": ["month"],
      "order_by": "total_revenue",
      "direction": "desc",
      "top_n": 3,
      "ranking_method": "dense_rank"
    }
  }' | jq .
```

Execute bivariate correlation analysis:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "correlations": [
      {"column_x": "years_experience", "column_y": "salary", "method": "pearson"}
    ]
  }' | jq .
```

Execute group-level statistical comparisons:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "comparison": {
      "group_column": "department",
      "metric_column": "salary"
    }
  }' | jq .
```

### Machine Learning Operations (Sprint 3)

Execute Isolation Forest anomaly detection:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/ml/anomalies \
  -H "Content-Type: application/json" \
  -d '{
    "algorithm": "isolation_forest",
    "features": ["salary", "performance_score"],
    "contamination": 0.05,
    "scaling": "robust",
    "limit": 20
  }' | jq .
```

Execute Robust Z-Score / MAD anomaly detection:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/ml/anomalies \
  -H "Content-Type: application/json" \
  -d '{
    "algorithm": "robust_zscore",
    "z_score_threshold": 3.0
  }' | jq .
```

Discover clusters using K-Means with evaluation metrics:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/ml/clusters \
  -H "Content-Type: application/json" \
  -d '{
    "algorithm": "kmeans",
    "n_clusters": 3,
    "scaling": "standard",
    "compute_evaluation": true
  }' | jq .
```

Discover density-based clusters and noise using DBSCAN:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/ml/clusters \
  -H "Content-Type: application/json" \
  -d '{
    "algorithm": "dbscan",
    "eps": 0.5,
    "min_samples": 5
  }' | jq .
```

### AI Question Understanding & Planning (Sprint 4)

Generate a validated investigation plan from natural language:
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/plan \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Why did revenue decrease in September?"
  }' | jq .
```

Handle an ambiguous question (clarification required):
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/plan \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Show growth"
  }' | jq .
```

### Autonomous Investigation & Verification (Sprint 5)

Launch an autonomous data investigation from a natural language question (or existing plan):
```bash
curl -X POST http://localhost:8000/api/v1/datasets/<DATASET_ID>/investigations \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Why did revenue decrease in September?"
  }' | jq .
```

Get investigation status, execution telemetry, and verified findings:
```bash
curl -s http://localhost:8000/api/v1/investigations/<INVESTIGATION_ID> | jq .
```

Retrieve the structured investigation report and evidence citations:
```bash
curl -s http://localhost:8000/api/v1/investigations/<INVESTIGATION_ID>/report | jq .
```

List all investigations conducted on a dataset:
```bash
curl -s http://localhost:8000/api/v1/datasets/<DATASET_ID>/investigations | jq .
```

### Frontend & Product Integration (Sprint 6)

Launch the Next.js frontend application to explore data and conduct investigations visually:
```bash
cd frontend
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) to access:
- **Landing Dashboard**: Ingest CSV/XLSX datasets, review existing datasets with rows/columns/format metrics, and inspect backend API status.
- **Dataset Overview**: Interactive schema inspection, inferred types, null stats, numeric distributions (mean, median, std, min, max), top categorical values, and quality warnings.
- **Raw Data Explorer**: Bounded paginated preview (`/preview`) with customizable row limits (25, 50, 100 rows).
- **Deterministic Analytics Workspace**: Structured query builder for aggregations, time-series, Pearson/Spearman correlations, two-sample $t$-test / Mann-Whitney comparisons, and ranking.
- **Machine Learning Workspace**: Multivariate Isolation Forest and Robust MAD Z-score anomaly detection, plus K-Means and DBSCAN clustering with Silhouette and Davies-Bouldin evaluation metrics.
- **Autonomous Investigation**: Natural language question compilation into structured DAG plans, step-by-step execution telemetry, evidence provenance tracking, and verified executive reports.

### Evaluation, Hardening & Deployment (Sprint 7)

AnalytIQ is hardened for production readiness with end-to-end evaluation suites, security boundaries, and container/cloud deployment assets.

#### 1. Evaluation & Benchmarking Suites
- **Analytical Correctness Suite** (`backend/tests/test_evaluation_suite.py`): Synthetic datasets verifying profiling ground truth, mathematical invariants ($r=1.0$ linear correlation, exact $t$-tests), anomaly detection sensitivity, and cluster separation metrics ($Silhouette > 0.85$, $DB < 0.40$).
- **AI Reliability Suite** (`backend/tests/test_ai_reliability.py`): Validates anti-hallucination guardrails, numerical drift rejection, causal claim filtering for non-causal evidence, and deterministic fallback when Groq LLM inference times out.
- **Performance Benchmarks** (`backend/tests/test_benchmarks.py`): Local environment-specific latency benchmarking across 1K, 10K, and 50K row datasets, ensuring sub-second DuckDB query latencies and rapid ML fitting within strict timeout budgets. *Note: Benchmark numbers represent local baseline measurements; actual production performance will vary depending on cloud CPU/RAM allocation and persistent disk I/O throughput.*
- **E2E Integration** (`backend/tests/test_e2e_integration.py`): Full 11-step integration test exercising upload $\to$ profiling $\to$ preview $\to$ analytics $\to$ ML anomalies $\to$ clustering $\to$ AI planning $\to$ step execution $\to$ evidence review $\to$ reporting $\to$ deletion.

#### 2. Cloud Deployment
- **Backend (Render)**: Deploy using `render.yaml`.
  > [!IMPORTANT]
  > Because AnalytIQ writes datasets and investigation metadata to disk, production deployments require a **Persistent Disk** mounted at `/var/data/analytiq` (or equivalent). Ephemeral file storage will reset between restarts.
- **Frontend (Vercel)**: Configured with `frontend/vercel.json`. Set `NEXT_PUBLIC_API_BASE_URL` in Vercel environment variables pointing to your backend URL.

---

## 6. Architecture & Development Guidelines

For detailed design specifications and architectural rationale, refer to:
- [`docs/architecture.md`](docs/architecture.md)
- [`docs/technical-decisions.md`](docs/technical-decisions.md)
