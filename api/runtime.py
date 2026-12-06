"""Runtime dependencies of the portfolio review: news provider, clock and model factory.

Held on app.state (never in graph state) so tests and the benchmark can inject a
fixed clock, fixture news and scripted models through create_app().
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable

from api.config import ApiSettings


@dataclass
class ReviewRuntime:
    news_provider: Any = None
    now: Callable[[], datetime] | None = None
    model_factory: Callable[[], Any] | None = None
    deadline: float = 60.0
    news_window: timedelta = timedelta(days=7)
    owns_provider: bool = False

    def close(self) -> None:
        if self.owns_provider and self.news_provider is not None:
            try:
                self.news_provider.close()
            except Exception:
                pass


def news_configured(settings: ApiSettings) -> bool:
    return (settings.news_provider == "alpaca" and settings.alpaca_key_id is not None
            and settings.alpaca_secret_key is not None
            and bool(settings.alpaca_key_id.get_secret_value().strip())
            and bool(settings.alpaca_secret_key.get_secret_value().strip()))


def build_review_runtime(settings: ApiSettings) -> ReviewRuntime:
    """Create the configured provider once per process; credentials stay server-side."""
    provider = None
    if news_configured(settings):
        from review.news import AlpacaNewsProvider

        provider = AlpacaNewsProvider(settings.alpaca_key_id.get_secret_value().strip(),
                                      settings.alpaca_secret_key.get_secret_value().strip(),
                                      summary_for_model=settings.news_summary_for_model,
                                      publish_summary=settings.news_publish_summary)
    return ReviewRuntime(news_provider=provider, deadline=settings.review_deadline_seconds,
                         news_window=timedelta(days=settings.news_window_days), owns_provider=provider is not None)
