"""Structured JSON parsing and optional OpenAI completion for LLM features.

The deterministic trading logic never depends on model output.  These helpers
are used only for *explanations*: trade rationale, the debate judge summary, and
other narrative fields.  Every caller must provide a deterministic fallback so
the platform remains fully functional without an API key.
"""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract the first JSON object from an LLM response.

    Models sometimes wrap JSON in Markdown code fences or add a sentence before
    it.  This function tolerates both without accepting arbitrary output.
    """
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
        cleaned = cleaned.strip()
    try:
        value = json.loads(cleaned)
        return value if isinstance(value, dict) else None
    except ValueError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        value = json.loads(cleaned[start : end + 1])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def parse_structured(text: str, schema: type[SchemaT]) -> SchemaT | None:
    """Parse an LLM response into ``schema``, returning ``None`` on failure."""
    payload = extract_json_object(text)
    if payload is None:
        return None
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        logger.info("Structured LLM output did not match %s: %s", schema.__name__, exc)
        return None


class StructuredNarrator:
    """Small OpenAI client that requests a single JSON object.

    The client is deliberately optional: when no API key is configured every
    method returns ``None`` so callers fall back to deterministic text.
    """

    endpoint = "https://api.openai.com/v1/responses"

    def __init__(self, api_key: SecretStr | None, model: str) -> None:
        self.api_key = api_key
        self.model = model

    @property
    def available(self) -> bool:
        return self.api_key is not None

    def request_json(
        self,
        *,
        instructions: str,
        facts: dict[str, Any],
        max_output_tokens: int = 500,
    ) -> dict[str, Any] | None:
        if self.api_key is None:
            return None
        try:
            response = httpx.post(
                self.endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key.get_secret_value()}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "instructions": instructions,
                    "input": json.dumps(facts, default=str, allow_nan=False),
                    "max_output_tokens": max_output_tokens,
                },
                timeout=25.0,
            )
            response.raise_for_status()
            text = self._output_text(response.json())
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Structured narration unavailable: %s", exc)
            return None
        return extract_json_object(text)

    @staticmethod
    def _output_text(payload: dict) -> str:
        for item in payload.get("output", []):
            if item.get("type") != "message":
                continue
            for content in item.get("content", []):
                if content.get("type") == "output_text" and content.get("text", "").strip():
                    return content["text"].strip()
        return ""
