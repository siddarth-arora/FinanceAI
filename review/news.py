"""News Research Agent: bounded retrieval and normalization of recent attributed reporting.

Headlines and summaries are untrusted data. They are never followed, executed or
used in any calculation. Only fields the provider configuration permits reach a
model or the public response, and full article content is never requested.
"""

from __future__ import annotations

import html
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Protocol
from urllib.parse import urlsplit, urlunsplit

from agent.profiles import MATERIAL_WEIGHT_THRESHOLD


DEFAULT_WINDOW = timedelta(days=7)
FUTURE_SKEW = timedelta(minutes=5)
MAX_ARTICLES = 30
MAX_PER_TICKER = 6
MAX_HEADLINE = 300
MAX_SUMMARY = 600
MAX_SOURCE = 80
MAX_URL = 2048
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_TAG = re.compile(r"<[^>]{0,500}>")
_SPACE = re.compile(r"\s+")


class NewsProviderError(Exception):
    """A stable reason code; never a provider body, URL or credential."""


@dataclass(frozen=True)
class NewsQuery:
    tickers: tuple[str, ...]
    start: datetime
    end: datetime
    limit: int = MAX_ARTICLES


@dataclass(frozen=True)
class RawArticle:
    """Provider output after field mapping, before any validation."""

    provider_id: str
    headline: Any
    source: Any
    published_at: Any
    url: Any = None
    summary: Any = None
    tickers: tuple = ()


class ReviewNewsProvider(Protocol):
    name: str
    #: Confirmed feed delay in minutes, or None when real-time access is unknown.
    confirmed_delay_minutes: int | None
    #: Whether the provider's terms permit sending summaries to a model / publishing them.
    summary_for_model: bool
    publish_summary: bool

    def fetch(self, query: NewsQuery) -> list[RawArticle]: ...


@dataclass
class NewsRecord:
    article_id: str
    provider_id: str
    tickers: list[str]
    headline: str
    source: str
    published_at: datetime
    url: str | None
    summary: str | None = None
    extra: dict = field(default_factory=dict)

    def public(self, *, include_summary: bool) -> dict[str, Any]:
        out = {"article_id": self.article_id, "tickers": list(self.tickers), "headline": self.headline,
               "source": self.source, "published_at": iso(self.published_at), "url": self.url}
        if include_summary and self.summary:
            out["summary"] = self.summary
        return out

    def for_model(self, *, include_summary: bool) -> dict[str, Any]:
        out = {"article_id": self.article_id, "source": self.source, "published_at": iso(self.published_at),
               "tickers": list(self.tickers), "headline": self.headline}
        if include_summary and self.summary:
            out["summary"] = self.summary
        return out


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def clean_text(value: Any, limit: int, *, strip_html: bool = False) -> str:
    if not isinstance(value, str):
        return ""
    text = html.unescape(_TAG.sub(" ", value)) if strip_html else value
    return _SPACE.sub(" ", _CONTROL.sub(" ", text)).strip()[:limit]


def parse_time(value: Any) -> datetime | None:
    """RFC-3339 with an explicit offset only; naive or malformed times are rejected."""
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def safe_url(value: Any) -> str | None:
    """HTTPS, a host, no embedded credentials. Never fetched server-side."""
    if not isinstance(value, str) or not value or len(value) > MAX_URL or _CONTROL.search(value):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return None
    return value


def canonical_url(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit(("https", (parts.hostname or "").lower(), parts.path.rstrip("/"), "", ""))


def eligible_tickers(candidates: list[dict[str, Any]], assets: list[str]) -> list[str]:
    """Union of material holdings over displayed candidates, excluding the infeasible illustration."""
    held = {t for c in candidates if c["kind"] != "illustration"
            for t, w in c["weights"].items() if w > MATERIAL_WEIGHT_THRESHOLD}
    return [t for t in assets if t in held]


def normalize(raw: list[RawArticle], tickers: list[str], start: datetime, now: datetime
              ) -> tuple[list[NewsRecord], dict[str, int]]:
    dropped = {"malformed": 0, "stale": 0, "future": 0, "off_scope": 0, "duplicate": 0, "over_limit": 0}
    allowed = set(tickers)
    kept: list[NewsRecord] = []
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    for item in raw:
        if not isinstance(item, RawArticle):
            dropped["malformed"] += 1
            continue
        headline = clean_text(item.headline, MAX_HEADLINE)
        source = clean_text(item.source, MAX_SOURCE)
        published = parse_time(item.published_at)
        provider_id = clean_text(str(item.provider_id), 64) if item.provider_id is not None else ""
        if not headline or not source or published is None or not provider_id:
            dropped["malformed"] += 1
            continue
        if published < start:
            dropped["stale"] += 1
            continue
        if published > now + FUTURE_SKEW:
            dropped["future"] += 1
            continue
        symbols = [t for t in dict.fromkeys(item.tickers if isinstance(item.tickers, (list, tuple)) else [])
                   if isinstance(t, str) and t in allowed]
        if not symbols:
            dropped["off_scope"] += 1
            continue
        url = safe_url(item.url)
        canon = canonical_url(url) if url else None
        if provider_id in seen_ids or (canon and canon in seen_urls):
            dropped["duplicate"] += 1
            continue
        seen_ids.add(provider_id)
        if canon:
            seen_urls.add(canon)
        summary = clean_text(item.summary, MAX_SUMMARY, strip_html=True) or None
        kept.append(NewsRecord("", provider_id, symbols, headline, source, published, url, summary))

    kept.sort(key=lambda r: (-r.published_at.timestamp(), r.provider_id))
    per_ticker: dict[str, int] = {}
    bounded = []
    for record in kept:
        if len(bounded) >= MAX_ARTICLES or all(per_ticker.get(t, 0) >= MAX_PER_TICKER for t in record.tickers):
            dropped["over_limit"] += 1
            continue
        for t in record.tickers:
            per_ticker[t] = per_ticker.get(t, 0) + 1
        bounded.append(record)
    for index, record in enumerate(bounded, 1):
        record.article_id = f"news_{index}"
    return bounded, dropped


def research(provider: ReviewNewsProvider | None, *, include_news: bool, candidates: list[dict[str, Any]],
             assets: list[str], now: datetime, window: timedelta = DEFAULT_WINDOW) -> dict[str, Any]:
    """Return news coverage and normalized records. Never raises on provider trouble."""
    base = {"status": "not_requested", "reason": None, "provider": None, "retrieved_at": None,
            "window_start": None, "window_end": None, "freshness_label": None,
            "confirmed_delay_minutes": None, "eligible_tickers": [], "coverage": [], "articles": [],
            "dropped": {}, "summary_for_model": False, "publish_summary": False, "_records": []}
    if not include_news:
        return base
    tickers = eligible_tickers(candidates, assets)
    start = now - window
    base.update(eligible_tickers=tickers, window_start=iso(start), window_end=iso(now))
    if not tickers:
        return {**base, "status": "no_eligible_holdings"}
    if provider is None:
        return {**base, "status": "unavailable", "reason": "not_configured"}
    delay = getattr(provider, "confirmed_delay_minutes", None)
    base.update(provider=provider.name, confirmed_delay_minutes=delay,
                freshness_label="Recent news" if delay is None else f"News delayed by {delay} minutes",
                summary_for_model=bool(getattr(provider, "summary_for_model", False)),
                publish_summary=bool(getattr(provider, "publish_summary", False)))
    try:
        raw = provider.fetch(NewsQuery(tuple(tickers), start, now))
    except NewsProviderError as error:
        return {**base, "status": "unavailable", "reason": str(error), "retrieved_at": iso(now)}
    except Exception:
        return {**base, "status": "unavailable", "reason": "provider_error", "retrieved_at": iso(now)}
    records, dropped = normalize(list(raw or []), tickers, start, now)
    coverage = []
    for ticker in tickers:
        mine = [r for r in records if ticker in r.tickers]
        coverage.append({"ticker": ticker, "status": "available" if mine else "no_recent_items",
                         "article_count": len(mine),
                         "latest_published_at": iso(mine[0].published_at) if mine else None})
    return {**base, "status": "available" if records else "no_recent_items", "retrieved_at": iso(now),
            "coverage": coverage, "dropped": dropped,
            "articles": [r.public(include_summary=base["publish_summary"]) for r in records],
            "_records": records}


class AlpacaNewsProvider:
    """Read-only Alpaca Market Data news REST adapter (GET /v1beta1/news).

    Fixed host and path; credentials in headers only; no redirects; bounded
    per-request timeout, pagination and overall budget; transient failures
    (timeouts, connection errors, 5xx, 429) retried within the budget. Full
    article content is never requested. Alpaca does not document a confirmed
    delay or content-redistribution terms on its API pages, so the delay is
    reported as unknown and summaries are neither published nor sent to a
    model unless the operator explicitly enables it after reviewing the terms.
    """

    name = "alpaca"
    BASE_URL = "https://data.alpaca.markets"
    PATH = "/v1beta1/news"
    PAGE_LIMIT = 50

    def __init__(self, key_id: str, secret_key: str, *, client: Any = None, timeout: float = 5.0,
                 budget: float = 10.0, max_pages: int = 2, summary_for_model: bool = False,
                 publish_summary: bool = False, clock: Callable[[], float] = time.monotonic):
        if not key_id or not secret_key:
            raise ValueError("Alpaca credentials are required.")
        import httpx

        self._headers = {"APCA-API-KEY-ID": key_id, "APCA-API-SECRET-KEY": secret_key,
                         "Accept": "application/json"}
        self._client = client or httpx.Client(base_url=self.BASE_URL, follow_redirects=False)
        self._timeout, self._budget, self._max_pages, self._clock = timeout, budget, max_pages, clock
        self.confirmed_delay_minutes = None
        self.summary_for_model = summary_for_model
        self.publish_summary = publish_summary

    def _get(self, params: dict[str, Any], deadline: float) -> dict[str, Any]:
        import httpx

        last = "provider_unavailable"
        for _attempt in range(2):
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise NewsProviderError("timeout")
            try:
                response = self._client.get(self.PATH, params=params, headers=self._headers,
                                            timeout=min(self._timeout, remaining))
            except httpx.TimeoutException:
                last = "timeout"
                continue
            except httpx.HTTPError:
                last = "provider_unavailable"
                continue
            status = response.status_code
            if status == 200:
                try:
                    body = response.json()
                except ValueError:
                    raise NewsProviderError("bad_response") from None
                if not isinstance(body, dict) or not isinstance(body.get("news"), list):
                    raise NewsProviderError("bad_response")
                return body
            if status in (401, 403):
                raise NewsProviderError("authentication_failed" if status == 401 else "access_denied")
            if status == 429:
                last = "rate_limited"
                continue
            if status >= 500:
                last = "provider_unavailable"
                continue
            raise NewsProviderError("request_rejected")
        raise NewsProviderError(last)

    def fetch(self, query: NewsQuery) -> list[RawArticle]:
        deadline = self._clock() + self._budget
        params: dict[str, Any] = {"symbols": ",".join(query.tickers), "start": iso(query.start),
                                  "end": iso(query.end), "limit": min(self.PAGE_LIMIT, query.limit),
                                  "sort": "desc", "include_content": "false"}
        articles: list[RawArticle] = []
        for _page in range(self._max_pages):
            body = self._get(params, deadline)
            for item in body["news"]:
                if not isinstance(item, dict):
                    continue
                symbols = item.get("symbols")
                articles.append(RawArticle(
                    provider_id=str(item.get("id")) if item.get("id") is not None else None,
                    headline=item.get("headline"), source=item.get("source"),
                    published_at=item.get("created_at"), url=item.get("url"), summary=item.get("summary"),
                    tickers=tuple(s for s in symbols if isinstance(s, str) and s in query.tickers)
                    if isinstance(symbols, list) else ()))
            token = body.get("next_page_token")
            if not token or len(articles) >= query.limit or not isinstance(token, str) or len(token) > 512:
                break
            params = {**params, "page_token": token}
        return articles

    def close(self) -> None:
        self._client.close()
