import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.runtime import ReviewRuntime, build_review_runtime, news_configured
from review.fakes import FixtureNewsProvider, ScriptedModel
from review.llm import ModelError
from tests.api.conftest import make_settings


NOW = datetime(2023, 8, 31, 15, 0, tzinfo=timezone.utc)
ARTICLE = {"id": "a1", "tickers": ["AAPL"], "headline": "Apple delays a product launch", "source": "Synthetic Wire",
           "published_at": "2023-08-31T10:00:00Z", "summary": "private summary text",
           "url": "https://example.com/synthetic/a1"}


@pytest.fixture
def review_client(analysis_state):
    clients = []

    def factory(provider=None, model=None, **settings):
        runtime = ReviewRuntime(news_provider=provider, now=lambda: NOW,
                                model_factory=(lambda: model) if model is not None else _no_model)
        app = create_app(state_loader=lambda: analysis_state, settings=make_settings(**settings),
                         review_runtime=runtime)
        client = TestClient(app, raise_server_exceptions=False)
        client.__enter__()
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.__exit__(None, None, None)


def _no_model():
    raise ModelError("model_unavailable")


def financial(body):
    return {k: body[k] for k in ("candidates", "allocation", "risk", "highlighted_candidate_id")}


def test_default_review_is_offline_and_sanitized(review_client):
    response = review_client().post("/api/portfolio-review", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["rule"] == "fixed_profiles" and [c["key"] for c in body["candidates"]] == ["low", "medium", "high"]
    assert body["news"]["status"] == "not_requested" and body["explanation"]["mode"] == "deterministic"
    assert body["usage"]["model_calls"] == 0 and body["orchestration"] in ("langgraph", "sequential")
    assert "dataset_path" not in response.text and "parquet" not in response.text.lower()


def test_profile_matches_existing_profiles_endpoint(review_client):
    client = review_client()
    review = client.post("/api/portfolio-review", json={}).json()
    profiles = client.get("/api/profiles").json()
    for candidate in review["candidates"]:
        profile = profiles["profiles"][candidate["key"]]
        assert candidate["weights"] == profile["weights"] and candidate["volatility"] == profile["volatility"]


def test_allocation_matches_existing_allocation_endpoint(review_client):
    client = review_client()
    review = client.post("/api/portfolio-review", json={"allocation_target": "medium", "amount": "2500.50",
                                                         "currency": "INR"}).json()
    allocation = client.post("/api/allocate", json={"amount": "2500.50", "currency": "INR",
                                                      "profile": "medium"}).json()
    assert review["allocation"]["target_amounts"] == allocation["target_amounts"]
    assert review["allocation"]["display"] == allocation["display"]


def test_candidate_id_round_trip_and_stale_ids(review_client):
    client = review_client()
    prefs = {"emphasis": "higher_return", "max_volatility": 0.3}
    first = client.post("/api/portfolio-review", json={"preferences": prefs}).json()
    target = first["highlighted_candidate_id"]
    second = client.post("/api/portfolio-review", json={"preferences": prefs, "allocation_target": target,
                                                         "amount": "1000"})
    assert second.status_code == 200 and second.json()["allocation"]["candidate_id"] == target
    stale = client.post("/api/portfolio-review", json={"preferences": {**prefs, "max_volatility": 0.25},
                                                        "allocation_target": target, "amount": "1000"})
    assert stale.status_code == 422 and "does not match" in stale.json()["error"]["message"]


@pytest.mark.parametrize("body", [
    {"weights": {"AAPL": 1.0}}, {"allocation_target": "Medium Profile"}, {"amount": "-1", "allocation_target": "low"},
    {"question": ""}, {"question": "x" * 2001}, {"include_news": "maybe"}, {"currency": "BTC"},
    {"preferences": {"emphasis": "yolo"}},
])
def test_invalid_requests_are_422(review_client, body):
    response = review_client().post("/api/portfolio-review", json=body)
    assert response.status_code == 422 and response.json()["error"]["code"] == "validation_error"


def test_news_and_model_through_injected_runtime(review_client):
    def plan(inputs):
        fid = next(f["id"] for f in inputs["facts"] if f["kind"] == "news_finding")
        holder = next(f["id"] for f in inputs["facts"] if f["kind"] == "holding" and f["scope"].get("ticker") == "AAPL"
                      and f["scope"]["candidate"] == "low")
        return {"status": "answered", "reason_codes": [], "blocks": [{"template": "news", "fact_ids": [fid, holder]}]}

    def classify(inputs):
        aid = inputs["articles"][0]["article_id"]
        return {"findings": [{"ticker": "AAPL", "event": "product_or_operations", "evidence_status": "reported",
                              "evidence": [{"article_id": aid, "field": "headline", "span": "delays a product"}]}]}

    model = ScriptedModel({"news_classification": classify, "synthesis": plan})
    client = review_client(provider=FixtureNewsProvider([ARTICLE]), model=model)
    offline = client.post("/api/portfolio-review", json={}).json()
    response = client.post("/api/portfolio-review", json={"include_news": True, "use_llm": True,
                                                           "question": "Any news on Apple in Conservative?"})
    body = response.json()
    assert response.status_code == 200 and body["news"]["status"] == "available"
    assert body["news"]["findings"][0]["evidence"][0]["source"] == "Synthetic Wire"
    assert body["explanation"]["mode"] == "llm" and body["explanation"]["question_answered"] is True
    assert body["usage"]["model_calls"] == 2
    assert "private summary text" not in response.text  # summaries are not republished by default
    assert financial(body) == financial(offline)


def test_news_provider_failure_is_200_with_status(review_client):
    client = review_client(provider=FixtureNewsProvider([], error="crash"))
    response = client.post("/api/portfolio-review", json={"include_news": True})
    assert response.status_code == 200
    assert response.json()["news"]["reason"] == "provider_error" and "sk-should-not-leak" not in response.text


def test_missing_model_is_labelled_fallback(review_client):
    body = review_client().post("/api/portfolio-review", json={"use_llm": True, "question": "How risky is Growth?"})
    explanation = body.json()["explanation"]
    assert explanation["mode"] == "fallback" and explanation["fallback_reason"] == "model_unavailable"
    assert explanation["question_answered"] is False and explanation["notices"][0].startswith("General overview")


def test_rate_limits_apply_only_to_opt_ins(review_client):
    client = review_client(provider=FixtureNewsProvider([]), news_rate_limit="2/minute",
                           explain_llm_rate_limit="1/minute")
    for _ in range(4):
        assert client.post("/api/portfolio-review", json={}).status_code == 200
    statuses = [client.post("/api/portfolio-review", json={"include_news": True}).status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    statuses = [client.post("/api/portfolio-review", json={"use_llm": True}).status_code for _ in range(2)]
    assert statuses == [200, 429]
    # /api/explain keeps its own independent budget.
    assert client.post("/api/explain", json={}).status_code == 200


def test_health_reports_news_configuration(review_client, analysis_state):
    assert review_client().get("/api/health").json()["news_configured"] is False
    assert review_client(provider=FixtureNewsProvider([])).get("/api/health").json()["news_configured"] is True


def test_runtime_builds_alpaca_only_with_both_keys():
    assert not news_configured(make_settings(news_provider="alpaca", alpaca_key_id="k"))
    assert not news_configured(make_settings(news_provider="none", alpaca_key_id="k", alpaca_secret_key="s"))
    settings = make_settings(news_provider="alpaca", alpaca_key_id="k", alpaca_secret_key="s")
    runtime = build_review_runtime(settings)
    try:
        assert runtime.news_provider.name == "alpaca" and runtime.owns_provider
        assert "s" not in repr(settings.alpaca_secret_key).replace("SecretStr", "").replace("'*", "")
    finally:
        runtime.close()


def test_openapi_documents_review_schema(review_client):
    spec = review_client().get("/openapi.json").json()
    operation = spec["paths"]["/api/portfolio-review"]["post"]
    assert set(operation["responses"]) >= {"200", "422", "429"}
    assert "PortfolioReviewResponse" in json.dumps(spec["components"]["schemas"])
