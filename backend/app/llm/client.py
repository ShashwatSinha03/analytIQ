"""LLM client for hosted inference via Groq API."""

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    LLMConfigurationException,
    LLMParseException,
    LLMRateLimitException,
    LLMServiceUnavailableException,
    LLMTimeoutException,
)
from app.schemas.planning import LLMMetadata

logger = logging.getLogger(__name__)


class LLMResult:
    """Container for raw LLM text completion and usage telemetry."""

    def __init__(
        self,
        content: str,
        metadata: LLMMetadata,
        parsed_json: Optional[Dict[str, Any]] = None,
    ):
        self.content = content
        self.metadata = metadata
        self.parsed_json = parsed_json


class GroqClient:
    """Async client interfacing Groq API via standard HTTP completions."""

    def __init__(self, settings: Optional[Settings] = None):
        self._settings = settings or get_settings()

    @property
    def api_key(self) -> Optional[str]:
        return self._settings.GROQ_API_KEY

    @property
    def model(self) -> str:
        return self._settings.GROQ_MODEL

    @property
    def base_url(self) -> str:
        return self._settings.GROQ_BASE_URL.rstrip("/")

    @property
    def timeout(self) -> float:
        return self._settings.LLM_TIMEOUT_SECONDS

    @property
    def max_retries(self) -> int:
        return self._settings.LLM_MAX_RETRIES

    def _clean_json_markdown(self, raw: str) -> str:
        """Strip markdown json code fences if model enclosed JSON response."""
        stripped = raw.strip()
        # Pattern matching ```json ... ``` or ``` ... ```
        if stripped.startswith("```"):
            pattern = r"^```(?:json)?\s*\n?(.*?)\n?```$"
            match = re.search(pattern, stripped, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return stripped

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        response_format: Optional[Dict[str, str]] = None,
    ) -> LLMResult:
        """Execute chat completion request with timeout and exponential backoff retries.

        Args:
            messages: List of chat messages (e.g. system, user).
            temperature: Sampling temperature (default 0.0 for deterministic planning).
            response_format: Optional dictionary (e.g. {"type": "json_object"}).

        Returns:
            LLMResult containing raw text, metadata, and parsed JSON if requested.

        Raises:
            LLMConfigurationException: If API key is missing.
            LLMRateLimitException: If 429 received from Groq.
            LLMTimeoutException: If request times out.
            LLMServiceUnavailableException: If Groq returns 5xx or fails repeatedly.
            LLMParseException: If response cannot be parsed as valid JSON.
        """
        api_key = self.api_key
        if not api_key:
            raise LLMConfigurationException("Groq API key is not configured in environment settings.")

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format

        attempt = 0
        backoff = 0.5
        start_time = time.perf_counter()

        while attempt <= self.max_retries:
            attempt += 1
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, headers=headers, json=payload)

                elapsed_time = time.perf_counter() - start_time

                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if not choices:
                        raise LLMParseException("Groq response returned no completion choices.")

                    raw_content = choices[0].get("message", {}).get("content", "")
                    usage = data.get("usage", {})
                    metadata = LLMMetadata(
                        model=data.get("model", self.model),
                        prompt_tokens=usage.get("prompt_tokens"),
                        completion_tokens=usage.get("completion_tokens"),
                        total_tokens=usage.get("total_tokens"),
                        latency_seconds=round(elapsed_time, 3),
                    )

                    parsed_json = None
                    if response_format and response_format.get("type") == "json_object":
                        clean_content = self._clean_json_markdown(raw_content)
                        try:
                            parsed_json = json.loads(clean_content)
                        except json.JSONDecodeError as exc:
                            logger.error("Failed to parse JSON from Groq output: %s", exc)
                            raise LLMParseException(f"Model returned invalid JSON: {str(exc)}") from exc

                    return LLMResult(
                        content=raw_content,
                        metadata=metadata,
                        parsed_json=parsed_json,
                    )

                if response.status_code == 401 or response.status_code == 403:
                    raise LLMConfigurationException("Authentication failure connecting to Groq API. Please verify credentials.")

                if response.status_code == 429:
                    if attempt <= self.max_retries:
                        logger.warning("Groq rate limit (429) hit, retrying in %.2fs (attempt %d/%d)", backoff, attempt, self.max_retries)
                        await asyncio.sleep(backoff)
                        backoff *= 2
                        continue
                    raise LLMRateLimitException("Groq rate limit exceeded after maximum retries.")

                if response.status_code >= 500:
                    if attempt <= self.max_retries:
                        logger.warning("Groq server error (%d), retrying in %.2fs (attempt %d/%d)", response.status_code, backoff, attempt, self.max_retries)
                        await asyncio.sleep(backoff)
                        backoff *= 2
                        continue
                    raise LLMServiceUnavailableException(f"Groq service unavailable (HTTP {response.status_code}).")

                # Other HTTP 4xx
                raise LLMServiceUnavailableException(f"Groq API returned client error {response.status_code}: {response.text}")

            except httpx.TimeoutException as exc:
                if attempt <= self.max_retries:
                    logger.warning("Groq request timed out, retrying in %.2fs (attempt %d/%d)", backoff, attempt, self.max_retries)
                    await asyncio.sleep(backoff)
                    backoff *= 2
                    continue
                raise LLMTimeoutException(f"Groq API request exceeded timeout of {self.timeout}s.", timeout_seconds=self.timeout) from exc

            except (httpx.ConnectError, httpx.NetworkError) as exc:
                if attempt <= self.max_retries:
                    logger.warning("Groq connection failure, retrying in %.2fs (attempt %d/%d)", backoff, attempt, self.max_retries)
                    await asyncio.sleep(backoff)
                    backoff *= 2
                    continue
                raise LLMServiceUnavailableException("Unable to connect to Groq API service.") from exc
