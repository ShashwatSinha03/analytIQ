"""Centralised exception handling and application error definitions."""

import logging
from typing import Any, Dict
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AnalytIQException(Exception):
    """Base exception class for AnalytIQ domain errors."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "APPLICATION_ERROR",
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class DatasetNotFoundException(AnalytIQException):
    """Raised when a requested dataset is not found in the metadata store."""

    def __init__(self, dataset_id: str):
        super().__init__(
            message=f"Dataset with ID '{dataset_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="DATASET_NOT_FOUND",
        )


class FileValidationException(AnalytIQException):
    """Raised when an uploaded file fails integrity, extension, or format validation."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="FILE_VALIDATION_ERROR",
        )


class FileTooLargeException(AnalytIQException):
    """Raised when an uploaded file exceeds the configured maximum size."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
            code="FILE_TOO_LARGE",
        )


class RowLimitExceededException(AnalytIQException):
    """Raised when an uploaded dataset exceeds the configured maximum row count."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="ROW_LIMIT_EXCEEDED",
        )


class DatasetProcessingException(AnalytIQException):
    """Raised when an error occurs during parsing or profiling of dataset data."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="DATASET_PROCESSING_ERROR",
        )


class QueryValidationException(AnalytIQException):
    """Raised when an analytical query fails structural, column, or type compatibility validation."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="QUERY_VALIDATION_ERROR",
        )


class QueryExecutionException(AnalytIQException):
    """Raised when a validated analytical query encounters a runtime database execution error."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="QUERY_EXECUTION_ERROR",
        )


class QueryTimeoutException(AnalytIQException):
    """Raised when an analytical query execution exceeds the configured duration limit."""

    def __init__(self, message: str, timeout_seconds: float):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_504_GATEWAY_TIMEOUT", 504),
            code="QUERY_TIMEOUT",
        )
        self.timeout_seconds = timeout_seconds


class MLValidationException(AnalytIQException):
    """Raised when an ML request fails feature, parameter, or data suitability validation."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="ML_VALIDATION_ERROR",
        )


class MLExecutionException(AnalytIQException):
    """Raised when an ML model fitting or prediction fails during execution."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="ML_EXECUTION_ERROR",
        )


class LLMException(AnalytIQException):
    """Base exception for LLM and AI service failures."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "LLM_ERROR",
    ):
        super().__init__(message=message, status_code=status_code, code=code)


class LLMConfigurationException(LLMException):
    """Raised when LLM API credentials or mandatory settings are missing."""

    def __init__(self, message: str = "LLM service is not configured (API key missing)."):
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="LLM_CONFIG_ERROR",
        )


class LLMServiceUnavailableException(LLMException):
    """Raised when LLM provider is unreachable or reports server failure (5xx)."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="LLM_SERVICE_UNAVAILABLE",
        )


class LLMRateLimitException(LLMException):
    """Raised when LLM provider rejects request due to rate limit (429)."""

    def __init__(self, message: str = "LLM rate limit reached. Please try again later."):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_429_TOO_MANY_REQUESTS", 429),
            code="LLM_RATE_LIMIT",
        )


class LLMTimeoutException(LLMException):
    """Raised when LLM call exceeds maximum configured duration."""

    def __init__(self, message: str, timeout_seconds: float):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_504_GATEWAY_TIMEOUT", 504),
            code="LLM_TIMEOUT",
        )
        self.timeout_seconds = timeout_seconds


class LLMParseException(LLMException):
    """Raised when model returns malformed JSON or unparseable structured data."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="LLM_PARSE_ERROR",
        )


class PlanValidationException(AnalytIQException):
    """Raised when an analytical plan fails deterministic schema, security, or capability validation."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="PLAN_VALIDATION_ERROR",
        )


class InvestigationNotFoundException(AnalytIQException):
    """Raised when an investigation record is not found in the storage store."""

    def __init__(self, investigation_id: str):
        super().__init__(
            message=f"Investigation with ID '{investigation_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="INVESTIGATION_NOT_FOUND",
        )


class InvestigationValidationException(AnalytIQException):
    """Raised when an investigation request or plan fails validation."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVESTIGATION_VALIDATION_ERROR",
        )


class InvestigationExecutionException(AnalytIQException):
    """Raised when an error occurs during investigation execution."""

    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="INVESTIGATION_EXECUTION_ERROR",
        )


class InvestigationConcurrencyException(AnalytIQException):
    """Raised when maximum simultaneous investigations limit is exceeded."""

    def __init__(self, message: str = "Maximum simultaneous investigations limit reached. Please retry shortly."):
        super().__init__(
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="INVESTIGATION_CONCURRENCY_LIMIT_EXCEEDED",
        )


class InvestigationTimeoutException(AnalytIQException):
    """Raised when investigation execution exceeds configured duration."""

    def __init__(self, duration_seconds: float, limit_seconds: float):
        super().__init__(
            message=f"Investigation timed out after {duration_seconds:.1f} seconds (limit: {limit_seconds:.1f}s).",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="INVESTIGATION_TIMEOUT",
        )


def setup_exception_handlers(app: FastAPI) -> None:
    """Register custom exception handlers with FastAPI application."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        logger.warning("HTTP %d error on %s: %s", exc.status_code, request.url.path, exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": exc.detail,
                    "path": request.url.path,
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        logger.warning("Validation error on %s: %s", request.url.path, exc.errors())
        # Clean errors without leaking sensitive raw body if any
        sanitized_errors = []
        for err in exc.errors():
            sanitized_errors.append({
                "loc": err.get("loc", []),
                "msg": err.get("msg", ""),
                "type": err.get("type", ""),
            })

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid request parameters or payload",
                    "details": sanitized_errors,
                    "path": request.url.path,
                },
            },
        )

    @app.exception_handler(AnalytIQException)
    async def domain_exception_handler(request: Request, exc: AnalytIQException) -> JSONResponse:
        logger.error("Domain exception on %s: %s (code=%s)", request.url.path, exc.message, exc.code)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "path": request.url.path,
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Log the full traceback internally for operators
        logger.exception("Unhandled server exception on %s: %s", request.url.path, str(exc))
        # Never leak internal stack trace to client
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred. Please contact system administrator.",
                    "path": request.url.path,
                },
            },
        )
