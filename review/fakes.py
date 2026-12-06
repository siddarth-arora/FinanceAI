"""Offline stand-ins for the model and news provider (tests and the offline benchmark).

They implement the same protocols as the real adapters, so the graph, validators
and renderer run unchanged; nothing here touches the network.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable

from review.llm import ModelError, Usage
from review.news import NewsProviderError, NewsQuery, RawArticle


class ScriptedModel:
    """Returns a scripted response per stage, raises a scripted ModelError, or calls a function."""

    def __init__(self, responses: dict[str, Any], model: str = "scripted-model"):
        self.responses, self.model = responses, model
        self.calls: list[dict[str, Any]] = []
        self.closed = False

    def complete(self, stage: str, inputs: dict[str, Any], schema: dict[str, Any], *, timeout: float,
                 usage: Usage) -> Any:
        usage.calls += 1
        self.calls.append({"stage": stage, "inputs": deepcopy(inputs), "schema": schema, "timeout": timeout})
        if stage not in self.responses:
            raise ModelError("no_scripted_response")
        response = self.responses[stage]
        if isinstance(response, Exception):
            raise response
        if callable(response):
            return response(inputs)
        return deepcopy(response)

    def close(self) -> None:
        self.closed = True


class FixtureNewsProvider:
    """Serves fixed articles; optionally fails with a stable provider code."""

    def __init__(self, articles: list[dict[str, Any]], *, name: str = "fixture", error: str | None = None,
                 confirmed_delay_minutes: int | None = None, summary_for_model: bool = True,
                 publish_summary: bool = False, hook: Callable[[NewsQuery], None] | None = None):
        self.articles, self.name, self.error = articles, name, error
        self.confirmed_delay_minutes = confirmed_delay_minutes
        self.summary_for_model, self.publish_summary = summary_for_model, publish_summary
        self.queries: list[NewsQuery] = []
        self.hook = hook

    def fetch(self, query: NewsQuery) -> list[RawArticle]:
        self.queries.append(query)
        if self.hook:
            self.hook(query)
        if self.error == "crash":
            raise RuntimeError("raw provider failure with secret token sk-should-not-leak")
        if self.error:
            raise NewsProviderError(self.error)
        return [RawArticle(provider_id=a.get("id"), headline=a.get("headline"), source=a.get("source"),
                           published_at=a.get("published_at"), url=a.get("url"), summary=a.get("summary"),
                           tickers=tuple(a.get("tickers", ()))) for a in self.articles]
