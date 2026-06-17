"""Google Gemini client with retry logic, timeout, and strict JSON responses."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable

from google import genai
from google.genai import types

from app.config import Settings, get_settings
from app.core.exceptions import GeminiError

logger = logging.getLogger(__name__)

INSTAGRAM_MATCH_SYSTEM_PROMPT = """You are an identity matching assistant.
Determine whether a person's full name and an Instagram username likely belong to the same individual.
Consider nicknames, initials, creative usernames, and common naming patterns.
Respond ONLY with valid JSON using this exact schema:
{"match": boolean, "confidence": number, "reason": string}
confidence must be an integer from 0 to 100."""


class GeminiClient:
    """Wrapper around the Google Gemini SDK with production safeguards."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: genai.Client | None = None

    @property
    def client(self) -> genai.Client:
        if self._client is None:
            if not self.settings.gemini_api_key:
                raise GeminiError("Gemini API key is not configured")
            self._client = genai.Client(
                api_key=self.settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=int(self.settings.gemini_timeout * 1000)),
            )
        return self._client

    def _call_with_retry(self, func: Callable[[], Any]) -> Any:
        """Execute a Gemini call with exponential backoff retry."""
        last_error: Exception | None = None
        max_retries = self.settings.gemini_max_retries

        for attempt in range(1, max_retries + 1):
            try:
                return func()
            except (TimeoutError, ConnectionError, OSError) as exc:
                last_error = exc
                wait_time = min(2 ** attempt, 10)
                logger.warning(
                    "Gemini call failed (attempt %s/%s): %s. Retrying in %ss",
                    attempt,
                    max_retries,
                    exc,
                    wait_time,
                )
                if attempt < max_retries:
                    time.sleep(wait_time)
            except Exception as exc:
                error_text = str(exc).lower()
                if any(token in error_text for token in ("rate", "quota", "429", "503", " overloaded")):
                    last_error = exc
                    wait_time = min(2 ** attempt, 10)
                    logger.warning(
                        "Gemini rate limit (attempt %s/%s): %s. Retrying in %ss",
                        attempt,
                        max_retries,
                        exc,
                        wait_time,
                    )
                    if attempt < max_retries:
                        time.sleep(wait_time)
                    continue
                logger.exception("Gemini call failed with non-retryable error")
                raise GeminiError(f"Gemini request failed: {exc}") from exc

        raise GeminiError(f"Gemini request failed after {max_retries} attempts: {last_error}")

    @staticmethod
    def _parse_json_response(content: str) -> dict[str, Any]:
        """Parse and validate JSON from model output."""
        text = content.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(line for line in lines if not line.strip().startswith("```"))

        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise GeminiError(f"Invalid JSON from Gemini: {content}") from exc

        if not isinstance(data, dict):
            raise GeminiError("Gemini response must be a JSON object")

        return data

    def match_instagram_identity(
        self,
        full_name: str,
        instagram_handle: str,
    ) -> dict[str, Any]:
        """
        Use Gemini to assess whether a name and Instagram handle match.

        Returns:
            {"match": bool, "confidence": int, "reason": str}
        """
        user_prompt = (
            f"Determine whether '{full_name}' and '@{instagram_handle.lstrip('@')}' "
            "are likely the same person.\n"
            'Return JSON: {"match": true/false, "confidence": 0-100, "reason": "..."}'
        )

        def _execute() -> Any:
            return self.client.models.generate_content(
                model=self.settings.gemini_model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=INSTAGRAM_MATCH_SYSTEM_PROMPT,
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )

        response = self._call_with_retry(_execute)
        content = response.text or "{}"
        data = self._parse_json_response(content)

        match = bool(data.get("match", False))
        confidence = int(max(0, min(100, float(data.get("confidence", 0)))))
        reason = str(data.get("reason", "No reason provided"))

        logger.info(
            "Instagram match result for '%s' vs '@%s': match=%s confidence=%s",
            full_name,
            instagram_handle,
            match,
            confidence,
        )

        return {"match": match, "confidence": confidence, "reason": reason}


def get_gemini_client() -> GeminiClient:
    """Factory for dependency injection."""
    return GeminiClient()
