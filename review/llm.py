"""Structured-output model stages for the review (Groq Responses API via the OpenAI SDK).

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

from agent.provider import BASE_URL, DEFAULT_MODEL, MALFORMED_GENERATION, PROJECT_ROOT, REASONING_MODEL_PREFIX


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


class GroqJsonModel:
    """One stage request: temperature 0, bounded tokens, one retry for transient or malformed output."""

    def __init__(self, client: Any, model: str = DEFAULT_MODEL, clock: Callable[[], float] = time.monotonic):
        self.client, self.model, self._clock = client, model, clock

    @classmethod
    def from_environment(cls) -> "GroqJsonModel":
        try:
            from dotenv import dotenv_values
            from openai import OpenAI
        except ImportError:
            raise ModelError("missing_agent_dependencies") from None
        local = dotenv_values(PROJECT_ROOT / ".env", interpolate=False)
        key = os.environ.get("GROQ_API_KEY", local.get("GROQ_API_KEY"))
        model = os.environ.get("GROQ_MODEL", local.get("GROQ_MODEL")) or DEFAULT_MODEL
        if not key or not key.strip():
            raise ModelError("missing_groq_api_key")
        return cls(OpenAI(api_key=key.strip(), base_url=BASE_URL, timeout=REQUEST_TIMEOUT, max_retries=0),
                   model=model)

    def complete(self, stage: str, inputs: dict[str, Any], schema: dict[str, Any], *, timeout: float,
                 usage: Usage) -> Any:
        deadline = self._clock() + timeout
        kwargs: dict[str, Any] = {}
        if self.model.startswith(REASONING_MODEL_PREFIX):
            kwargs["reasoning"] = {"effort": STAGE_EFFORT[stage]}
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
                response = self.client.with_options(timeout=min(REQUEST_TIMEOUT, remaining)).responses.create(
                    model=self.model, max_output_tokens=STAGE_TOKENS[stage], temperature=0,
                    input=[{"role": "system", "content": system_prompt(stage)},
                           {"role": "user", "content": json.dumps(inputs, allow_nan=False)}],
                    text={"format": {"type": "json_schema", "name": stage, "strict": True, "schema": schema}},
                    **kwargs)
            except Exception as error:
                code = getattr(error, "code", None)
                if code in MALFORMED_GENERATION:
                    last = "invalid_model_output"
                    continue
                status = getattr(error, "status_code", None)
                last = {400: "request_rejected", 401: "authentication_failed", 403: "access_denied",
                        404: "model_unavailable", 429: "rate_limited"}.get(status, "provider_unavailable")
                if last != "provider_unavailable":
                    raise ModelError(last) from None
                continue
            tokens = getattr(response, "usage", None)
            usage.input_tokens += int(getattr(tokens, "input_tokens", 0) or 0)
            usage.output_tokens += int(getattr(tokens, "output_tokens", 0) or 0)
            usage.stages.append({"stage": stage, "attempt": attempt + 1,
                                 "seconds": round(self._clock() - started, 3)})
            if getattr(response, "status", "completed") != "completed":
                raise ModelError("incomplete_response")
            try:
                return json.loads(response.output_text)
            except (TypeError, ValueError):
                last = "invalid_model_output"
                continue
        raise ModelError(last)

    def close(self) -> None:
        self.client.close()
