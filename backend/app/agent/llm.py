"""LLM provider adapter. Only the backend ever talks to an LLM, and API keys never leave it.

`get_llm_client()` returns None when LLM_PROVIDER=mock; the orchestrator then uses the
built-in keyword router and template explanations, so the app works with no API key.
"""
import json
import logging
import re
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger("retail_bi.llm")


class LLMError(Exception):
    """Raised for any provider failure (timeout, HTTP error, bad payload)."""


class LLMClient(Protocol):
    name: str

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str: ...


class OpenAIClient:
    name = "openai"

    def __init__(self, api_key: str, model: str, timeout: float, max_tokens: int):
        self.api_key, self.model, self.timeout, self.max_tokens = api_key, model, timeout, max_tokens

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str:
        payload: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_completion_tokens": self.max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=self.timeout,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            logger.warning("openai_error type=%s", type(exc).__name__)
            raise LLMError("OpenAI request failed") from exc


class AnthropicClient:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, timeout: float, max_tokens: int):
        self.api_key, self.model, self.timeout, self.max_tokens = api_key, model, timeout, max_tokens

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str:
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        try:
            r = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                json=payload,
                timeout=self.timeout,
            )
            r.raise_for_status()
            blocks = r.json()["content"]
            return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            logger.warning("anthropic_error type=%s", type(exc).__name__)
            raise LLMError("Anthropic request failed") from exc


def get_llm_client() -> LLMClient | None:
    """FastAPI dependency. Returns None for mock mode."""
    s = get_settings()
    provider = s.llm_provider.lower()
    if provider == "openai" and s.openai_api_key:
        return OpenAIClient(s.openai_api_key, s.openai_model, s.llm_timeout_seconds, s.llm_max_tokens)
    if provider == "anthropic" and s.anthropic_api_key:
        return AnthropicClient(s.anthropic_api_key, s.anthropic_model, s.llm_timeout_seconds, s.llm_max_tokens)
    if provider not in ("mock", "openai", "anthropic"):
        logger.warning("unknown LLM_PROVIDER=%s, falling back to mock", provider)
    elif provider != "mock":
        logger.warning("LLM_PROVIDER=%s but no API key set, falling back to mock", provider)
    return None


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of a model reply (tolerates code fences / chatter)."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise LLMError("No JSON object in model reply")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError("Model reply was not valid JSON") from exc
    if not isinstance(data, dict):
        raise LLMError("Model reply was not a JSON object")
    return data
