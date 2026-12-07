"""Structured-output model stages for the review (Groq via LangChain's ChatGroq).

A stage sends one system prompt plus its inputs as separate structured data,
asks for a strict JSON schema, and returns parsed JSON. Python validates every
field afterwards; the schema only shapes generation. Neither stage gets tools,
network access or the full portfolio state.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

from agent.provider import DEFAULT_MODEL, MALFORMED_GENERATION, PROJECT_ROOT, REASONING_MODEL_PREFIX


PROMPTS = Path(__file__).parent / "prompts"
STAGE_TOKENS = {"news_classification": 3072, "synthesis": 4096}
STAGE_EFFORT = {"news_classification": "low", "synthesis": "medium"}
REQUEST_TIMEOUT = 30.0


class ModelError(Exception):
    """Stable reason code only; never a provider body, prompt or credential."""


def system_prompt(stage: str) -> str:
    return (PROMPTS / {"news_classification": "news_research.md", "synthesis": "synthesis.md"}[stage]).read_text()


@dataclass
class Usage:
    calls: int = 0
    retries: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    stages: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"model_calls": self.calls, "retries": self.retries, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens, "stages": list(self.stages)}


class JsonModel(Protocol):
    model: str

    def complete(self, stage: str, inputs: dict[str, Any], schema: dict[str, Any], *, timeout: float,
                 usage: Usage) -> Any: ...


def _error_code(error: Exception) -> str | None:
    """Groq's machine-readable error code (e.g. json_validate_failed); never the message."""
    code = getattr(error, "code", None)
    body = getattr(error, "body", None)
    if code is None and isinstance(body, dict):
        inner = body.get("error", body)
        code = inner.get("code") if isinstance(inner, dict) else None
    return code if isinstance(code, str) else None


class ChatGroqJsonModel:
    """One stage request through ChatGroq: temperature 0, bounded tokens, strict JSON schema,
    one retry for transient or malformed output."""

    def __init__(self, make_chat: Callable[..., Any], model: str = DEFAULT_MODEL,
                 clock: Callable[[], float] = time.monotonic):
        # make_chat(**params) returns a ChatGroq bound to the API key; the key is never stored here.
        self._make_chat, self.model, self._clock = make_chat, model, clock

    @classmethod
    def from_environment(cls) -> "ChatGroqJsonModel":
        try:
            from dotenv import dotenv_values
            from langchain_groq import ChatGroq
        except ImportError:
            raise ModelError("missing_agent_dependencies") from None
        local = dotenv_values(PROJECT_ROOT / ".env", interpolate=False)
        key = os.environ.get("GROQ_API_KEY", local.get("GROQ_API_KEY"))
        model = os.environ.get("GROQ_MODEL", local.get("GROQ_MODEL")) or DEFAULT_MODEL
        if not key or not key.strip():
            raise ModelError("missing_groq_api_key")
        secret = key.strip()
        return cls(lambda **params: ChatGroq(api_key=secret, **params), model=model.strip())

    def _runnable(self, stage: str, schema: dict[str, Any], timeout: float) -> Any:
        params: dict[str, Any] = {"model": self.model, "temperature": 0, "max_tokens": STAGE_TOKENS[stage],
                                  "timeout": timeout, "max_retries": 0}
        if self.model.startswith(REASONING_MODEL_PREFIX):
            params["reasoning_effort"] = STAGE_EFFORT[stage]
        chat = self._make_chat(**params)
        # LangChain names the schema by its title; Python, not the schema, enforces every bound.
        return chat.with_structured_output({**schema, "title": stage}, method="json_schema", strict=True,
                                           include_raw=True)

    def complete(self, stage: str, inputs: dict[str, Any], schema: dict[str, Any], *, timeout: float,
                 usage: Usage) -> Any:
        deadline = self._clock() + timeout
        messages = [("system", system_prompt(stage)), ("human", json.dumps(inputs, allow_nan=False))]
        last = "provider_unavailable"
        for attempt in range(2):
            remaining = deadline - self._clock()
            if remaining <= 1:
                raise ModelError("deadline_exceeded")
            if attempt:
                usage.retries += 1
            usage.calls += 1
            started = self._clock()
            try:
                result = self._runnable(stage, schema, min(REQUEST_TIMEOUT, remaining)).invoke(messages)
            except Exception as error:
                if _error_code(error) in MALFORMED_GENERATION:
                    last = "invalid_model_output"
                    continue
                status = getattr(error, "status_code", None)
                last = {400: "request_rejected", 401: "authentication_failed", 403: "access_denied",
                        404: "model_unavailable", 429: "rate_limited"}.get(status, "provider_unavailable")
                if last != "provider_unavailable":
                    raise ModelError(last) from None
                continue
            raw = result.get("raw") if isinstance(result, dict) else None
            tokens = getattr(raw, "usage_metadata", None) or {}
            usage.input_tokens += int(tokens.get("input_tokens", 0) or 0)
            usage.output_tokens += int(tokens.get("output_tokens", 0) or 0)
            usage.stages.append({"stage": stage, "attempt": attempt + 1,
                                 "seconds": round(self._clock() - started, 3)})
            if (getattr(raw, "response_metadata", None) or {}).get("finish_reason") == "length":
                raise ModelError("incomplete_response")
            parsed = result.get("parsed") if isinstance(result, dict) else None
            if result.get("parsing_error") is not None or not isinstance(parsed, dict):
                last = "invalid_model_output"
                continue
            return parsed
        raise ModelError(last)

    def close(self) -> None:
        """Each request builds its own ChatGroq client, so there is nothing to release."""
