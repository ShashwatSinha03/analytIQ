"""Application configuration management using Pydantic Settings."""

from functools import lru_cache
from typing import List, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Core application settings with environment variable support."""

    # Application Info
    APP_NAME: str = "AnalytIQ Backend"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = Field(default="development", description="Environment: development, staging, production")
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Server Binding
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Logging
    LOG_LEVEL: str = "INFO"

    # CORS Configuration
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000"],
        description="Allowed origins for Cross-Origin Resource Sharing",
    )

    # Ingestion & Dataset Storage Configuration
    MAX_UPLOAD_SIZE_BYTES: int = Field(
        default=50 * 1024 * 1024,
        description="Maximum upload file size in bytes (default 50MB)",
    )
    MAX_DATASET_ROWS: int = Field(
        default=100_000,
        description="Maximum allowed rows in ingested dataset",
    )
    DATA_STORAGE_DIR: str = Field(
        default="data/storage",
        description="Controlled local directory for uploaded raw dataset files",
    )
    METADATA_STORAGE_DIR: str = Field(
        default="data/metadata",
        description="Controlled local directory for dataset metadata and profiles",
    )
    DEFAULT_CSV_ENCODING: str = Field(
        default="utf-8",
        description="Default text encoding for CSV files",
    )
    CATEGORICAL_TOP_K: int = Field(
        default=10,
        description="Maximum frequent categories returned in column profile",
    )

    # Analytics Engine Configuration
    DEFAULT_ANALYTICS_LIMIT: int = Field(
        default=100,
        description="Default row limit for analytical query results",
    )
    MAX_ANALYTICS_LIMIT: int = Field(
        default=10_000,
        description="Maximum allowed row limit for analytical queries",
    )
    QUERY_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        description="Maximum execution timeout for analytical queries",
    )
    DUCKDB_THREADS: int = Field(
        default=4,
        description="Worker threads per DuckDB in-memory session",
    )

    # Machine Learning Engine Configuration
    ML_MAX_ROWS: int = Field(
        default=50_000,
        description="Maximum dataset rows allowed for ML operations",
    )
    ML_MAX_FEATURES: int = Field(
        default=50,
        description="Maximum features allowed in ML feature selection",
    )
    ML_MAX_ENCODED_DIMENSIONS: int = Field(
        default=100,
        description="Maximum one-hot encoded feature dimensions permitted",
    )
    ML_MAX_CLUSTERS: int = Field(
        default=20,
        description="Maximum cluster count permitted for K-Means",
    )
    ML_MAX_ISOLATION_ESTIMATORS: int = Field(
        default=500,
        description="Maximum estimators for Isolation Forest",
    )
    ML_EVALUATION_MAX_SAMPLES: int = Field(
        default=5_000,
        description="Maximum sample size used for clustering evaluation metric calculation",
    )
    ML_HIGH_CARDINALITY_THRESHOLD: int = Field(
        default=30,
        description="Maximum distinct values allowed for one-hot encoding a categorical column",
    )

    # LLM & AI Planning Configuration (Groq API)
    GROQ_API_KEY: Optional[str] = Field(
        default=None,
        description="Groq API key for hosted LLM inference",
    )
    GROQ_MODEL: str = Field(
        default="llama-3.3-70b-versatile",
        description="Model identifier for Groq LLM inference",
    )
    GROQ_BASE_URL: str = Field(
        default="https://api.groq.com/openai/v1",
        description="Base URL for Groq API",
    )
    LLM_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        description="Timeout for LLM API requests in seconds",
    )
    LLM_MAX_RETRIES: int = Field(
        default=2,
        description="Maximum retries for transient LLM API failures",
    )
    LLM_MAX_QUESTION_LENGTH: int = Field(
        default=500,
        description="Maximum character length permitted for analytical question inputs",
    )
    LLM_MAX_PLAN_STEPS: int = Field(
        default=10,
        description="Maximum number of steps permitted in an investigation plan",
    )
    LLM_CONTEXT_MAX_COLUMNS: int = Field(
        default=50,
        description="Maximum columns included in the dataset context prompt",
    )

    # Investigation & Autonomous Verification Configuration (Sprint 5)
    INVESTIGATION_STORAGE_DIR: str = Field(
        default="data/investigations",
        description="Controlled local directory for persisted investigation records and reports",
    )
    MAX_INVESTIGATION_STEPS: int = Field(
        default=10,
        description="Maximum execution steps allowed per investigation",
    )
    MAX_INVESTIGATION_DURATION_SECONDS: float = Field(
        default=120.0,
        description="Maximum execution duration in seconds for an investigation",
    )
    MAX_SIMULTANEOUS_INVESTIGATIONS: int = Field(
        default=5,
        ge=1,
        le=50,
        description="Maximum concurrent investigations executed simultaneously per backend process (in-process limit, not deployment-wide across multiple workers/nodes)",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: object) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        if isinstance(v, list):
            return [str(i).strip() for i in v]
        return ["http://localhost:3000"]

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper_v = v.upper()
        if upper_v not in valid_levels:
            raise ValueError(f"Invalid LOG_LEVEL '{v}'. Must be one of {valid_levels}")
        return upper_v

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Retrieve cached application settings instance."""
    return Settings()
