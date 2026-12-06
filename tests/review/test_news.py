import json
from datetime import timedelta

import httpx
import pytest

from review.contracts import ReviewRequest
from review.fakes import FixtureNewsProvider
from review.news import (AlpacaNewsProvider, NewsProviderError, NewsQuery, RawArticle, eligible_tickers, normalize,
                         research, safe_url)
from review.selection import select_candidates
from tests.review.conftest import NOW, article


def raw(aid, tickers, headline="Meta Platforms expands data centres", hours_ago=2, **kw):
    a = article(aid, tickers, headline, hours_ago=hours_ago, **kw)
    return RawArticle(a["id"], a["headline"], a["source"], a["published_at"], a["url"], a["summary"],
                      tuple(a["tickers"]))


def test_normalize_drops_stale_future_malformed_duplicate_and_off_scope():
    start = NOW - timedelta(days=7)
    items = [
        raw("1", ["META"]),
        raw("2", ["META"], hours_ago=24 * 8),                       # stale
        raw("3", ["META"], hours_ago=-2),                           # future
        RawArticle("4", "", "Wire", "2026-12-01T10:00:00Z", None, None, ("META",)),   # no headline
        RawArticle("5", "Ok", "Wire", "2026-12-01T10:00:00", None, None, ("META",)),  # naive time
        raw("1", ["META"]),                                         # duplicate id
        raw("6", ["META"], url="https://EXAMPLE.com/synthetic/1/?utm=x"),  # duplicate canonical URL
        raw("7", ["TSLA"]),                                         # not an eligible ticker
        raw("8", ["META", "TSLA"], headline="Meta\x00 and\n others"),
    ]
    records, dropped = normalize(items, ["META", "MSFT"], start, NOW)
    assert [r.provider_id for r in records] == ["1", "8"] or [r.provider_id for r in records] == ["8", "1"]
    assert dropped == {"malformed": 2, "stale": 1, "future": 1, "off_scope": 1, "duplicate": 2, "over_limit": 0}
    by_id = {r.provider_id: r for r in records}
    assert by_id["8"].tickers == ["META"] and by_id["8"].headline == "Meta and others"
    assert [r.article_id for r in records] == ["news_1", "news_2"]


@pytest.mark.parametrize("url,ok", [("https://example.com/a", True), ("http://example.com/a", False),
                                    ("https://user:pw@example.com/a", False), ("javascript:alert(1)", False),
                                    ("https://", False), (None, False), ("https://ex.com/\nx", False)])
def test_only_plain_https_links_are_kept(url, ok):
    assert (safe_url(url) is not None) is ok


def test_eligible_tickers_exclude_illustration_and_minor_holdings(payload):
    fixed = select_candidates(payload, ReviewRequest())
    assert eligible_tickers(fixed["candidates"], payload["metadata"]["assets"]) == payload["metadata"]["assets"]
    from agent.preferences import Preferences
    infeasible = select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", 0.05, None)))
    assert eligible_tickers(infeasible["candidates"], payload["metadata"]["assets"]) == []


def _research(payload, provider, include=True, **request):
    from agent.preferences import Preferences
    prefs = request.pop("preferences", None)
    selection = select_candidates(payload, ReviewRequest(preferences=prefs))
    return research(provider, include_news=include, candidates=selection["candidates"],
                    assets=payload["metadata"]["assets"], now=NOW)


def test_research_statuses(payload):
    from agent.preferences import Preferences
    assert _research(payload, None, include=False)["status"] == "not_requested"
    assert _research(payload, None)["status"] == "unavailable" and _research(payload, None)["reason"] == "not_configured"
    assert _research(payload, FixtureNewsProvider([]), preferences=Preferences("balanced", 0.05, None))[
        "status"] == "no_eligible_holdings"
    empty = _research(payload, FixtureNewsProvider([]))
    assert empty["status"] == "no_recent_items" and all(c["status"] == "no_recent_items" for c in empty["coverage"])
    assert empty["freshness_label"] == "Recent news" and empty["confirmed_delay_minutes"] is None
    failing = _research(payload, FixtureNewsProvider([], error="rate_limited"))
    assert failing["status"] == "unavailable" and failing["reason"] == "rate_limited"
    crashing = _research(payload, FixtureNewsProvider([], error="crash"))
    assert crashing["reason"] == "provider_error" and "sk-should" not in json.dumps(
        {k: v for k, v in crashing.items() if k != "_records"})


def test_research_coverage_and_public_fields(payload):
    provider = FixtureNewsProvider([article("a1", ["META"], "Meta Platforms delays headset",
                                            summary="Meta said the launch moves to next year.")],
                                   confirmed_delay_minutes=15)
    news = _research(payload, provider)
    assert news["status"] == "available" and news["freshness_label"] == "News delayed by 15 minutes"
    coverage = {c["ticker"]: c for c in news["coverage"]}
    assert coverage["META"]["article_count"] == 1 and coverage["MSFT"]["status"] == "no_recent_items"
    (public,) = news["articles"]
    assert "summary" not in public  # publish_summary is off by default
    assert news["_records"][0].for_model(include_summary=True)["summary"].startswith("Meta said")
    query = provider.queries[0]
    assert query.end == NOW and query.start == NOW - timedelta(days=7)


# ---------------------------------------------------------------- Alpaca adapter

def alpaca(handler, **kw):
    client = httpx.Client(base_url=AlpacaNewsProvider.BASE_URL, transport=httpx.MockTransport(handler),
                          follow_redirects=False)
    return AlpacaNewsProvider("key-id", "secret-value", client=client, **kw)


QUERY = NewsQuery(("META", "MSFT"), NOW - timedelta(days=7), NOW, limit=30)


def item(aid, symbols=("META",)):
    return {"id": aid, "headline": f"Meta update {aid}", "author": "", "created_at": "2026-12-01T10:00:00Z",
            "updated_at": "2026-12-01T10:00:00Z", "summary": "s", "content": "", "images": [],
            "symbols": list(symbols), "source": "benzinga", "url": f"https://example.com/{aid}"}


def test_alpaca_request_shape_and_pagination():
    seen = []

    def handler(request):
        seen.append(request)
        token = request.url.params.get("page_token")
        if token is None:
            return httpx.Response(200, json={"news": [item(1), item(2, ("META", "TSLA"))], "next_page_token": "p2"})
        return httpx.Response(200, json={"news": [item(3)], "next_page_token": None})

    articles = alpaca(handler).fetch(QUERY)
    assert [a.provider_id for a in articles] == ["1", "2", "3"]
    assert articles[1].tickers == ("META",)  # provider symbols outside the request are dropped
    first = seen[0]
    assert first.url.host == "data.alpaca.markets" and first.url.path == "/v1beta1/news"
    assert first.headers["APCA-API-KEY-ID"] == "key-id" and first.headers["APCA-API-SECRET-KEY"] == "secret-value"
    params = dict(first.url.params)
    assert params["symbols"] == "META,MSFT" and params["sort"] == "desc" and params["include_content"] == "false"
    assert params["start"] == "2026-11-24T15:00:00Z" and params["end"] == "2026-12-01T15:00:00Z"
    assert int(params["limit"]) <= 50


def test_alpaca_retries_transient_then_succeeds():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429) if len(calls) == 1 else httpx.Response(200, json={"news": [item(1)]})

    assert len(alpaca(handler).fetch(QUERY)) == 1 and len(calls) == 2


@pytest.mark.parametrize("status,code", [(401, "authentication_failed"), (403, "access_denied"),
                                         (400, "request_rejected"), (302, "request_rejected")])
def test_alpaca_final_errors_are_stable_codes(status, code):
    def handler(request):
        headers = {"location": "https://evil.example/steal"} if status == 302 else {}
        return httpx.Response(status, headers=headers, text="secret-value body")

    with pytest.raises(NewsProviderError) as error:
        alpaca(handler).fetch(QUERY)
    assert str(error.value) == code and "secret" not in str(error.value)


def test_alpaca_persistent_server_errors_and_bad_json():
    with pytest.raises(NewsProviderError, match="provider_unavailable"):
        alpaca(lambda r: httpx.Response(503)).fetch(QUERY)
    with pytest.raises(NewsProviderError, match="bad_response"):
        alpaca(lambda r: httpx.Response(200, text="not json")).fetch(QUERY)
    with pytest.raises(NewsProviderError, match="bad_response"):
        alpaca(lambda r: httpx.Response(200, json={"articles": []})).fetch(QUERY)


def test_alpaca_timeouts_are_bounded_by_budget():
    ticks = iter([0.0, 0.0, 20.0, 20.0, 20.0])

    def handler(request):
        raise httpx.ReadTimeout("slow")

    provider = alpaca(handler, budget=10.0, clock=lambda: next(ticks))
    with pytest.raises(NewsProviderError, match="timeout"):
        provider.fetch(QUERY)


def test_alpaca_requires_credentials():
    with pytest.raises(ValueError):
        AlpacaNewsProvider("", "x")
