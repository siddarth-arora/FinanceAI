import re

import pytest

from agent.preferences import Preferences
from review.contracts import ReviewRequest
from review.news import research
from review.risk import assess_risk
from review.selection import select_candidates
from review.synthesis import (CONCEPTS, PlanError, build_catalog, deterministic_plan, forecast_only, render,
                              validate_block, validate_plan)
from tests.review.conftest import NOW


def setup(payload, reference, **request):
    req = ReviewRequest(**request)
    selection = select_candidates(payload, req)
    risk = assess_risk(selection, payload, reference)
    news = research(None, include_news=False, candidates=selection["candidates"],
                    assets=payload["metadata"]["assets"], now=NOW)
    interpretation = {"mode": "not_applicable", "reason": None, "accepted": 0, "rejected": {}}
    return selection, build_catalog(selection, risk, news, [], interpretation, reference), news


@pytest.fixture
def allocated(payload, reference):
    return setup(payload, reference, allocation_target="medium", amount="10000")


def block(template, *ids):
    return {"template": template, "fact_ids": list(ids)}


@pytest.mark.parametrize("bad,code", [
    (block("allocation", "medium.meta.target", "high.meta.weight"), "cross_candidate_block"),
    (block("allocation", "medium.meta.target", "medium.msft.weight"), "cross_ticker_block"),
    (block("holding", "medium.meta.weight", "low.method"), "cross_candidate_block"),
    (block("holding", "medium.meta.weight", "medium.method", "medium.msft.risk_share"), "cross_ticker_block"),
    (block("holding", "medium.meta.weight"), "missing_method"),
    (block("allocation", "medium.meta.weight"), "missing_allocation_target"),
    (block("holding", "medium.meta.target", "medium.method"), "fact_kind_not_allowed"),
    (block("comparison", "medium.volatility"), "fact_kind_not_allowed"),
    (block("selection", "medium.made_up"), "unknown_fact"),
    (block("risk", "medium.volatility", "medium.volatility"), "duplicate_fact"),
    (block("forecast", "medium.volatility"), "unknown_template"),
    ({"template": "risk", "fact_ids": ["medium.volatility"], "text": "prose"}, "invalid_block_shape"),
])
def test_mismatched_blocks_are_rejected(allocated, bad, code):
    _, catalog, _ = allocated
    with pytest.raises(PlanError, match=f"^{code}$"):
        validate_block(bad, catalog)


def test_valid_allocation_and_holding_blocks(allocated):
    _, catalog, _ = allocated
    validate_block(block("allocation", "medium.meta.target", "medium.meta.weight"), catalog)
    validate_block(block("holding", "medium.meta.weight", "medium.method", "medium.meta.risk_share"), catalog)
    assert not any(fid.startswith(("low.", "high.")) and fid.endswith(".target") for fid in catalog)


@pytest.mark.parametrize("plan,has_question,code", [
    ({"status": "answered", "reason_codes": [], "blocks": []}, True, "invalid_answered"),
    ({"status": "partial", "reason_codes": [], "blocks": [block("risk", "low.volatility")]}, True, "invalid_partial"),
    ({"status": "unsupported", "reason_codes": ["outside_scope"], "blocks": [block("risk", "low.volatility")]}, True,
     "invalid_unsupported"),
    ({"status": "clarification_required", "reason_codes": [], "blocks": []}, True, "invalid_clarification_required"),
    ({"status": "overview", "reason_codes": [], "blocks": [block("risk", "low.volatility")]}, True, "invalid_overview"),
    ({"status": "answered", "reason_codes": [], "blocks": [block("risk", "low.volatility")]}, False,
     "status_requires_question"),
    ({"status": "answered", "reason_codes": ["made_up"], "blocks": []}, True, "invalid_reason_codes"),
    ({"status": "answered", "blocks": []}, True, "invalid_plan_shape"),
])
def test_plan_status_rules(allocated, plan, has_question, code):
    _, catalog, _ = allocated
    with pytest.raises(PlanError, match=f"^{code}$"):
        validate_plan(plan, catalog, has_question=has_question)


def test_fallback_overview_allowed_with_question(allocated):
    selection, catalog, news = allocated
    overview = deterministic_plan(None, selection, catalog, [], news, {})
    assert validate_plan(overview, catalog, has_question=True, fallback=True)["status"] == "overview"


def test_render_attaches_mandatory_content_regardless_of_plan(payload, reference):
    selection, catalog, _ = setup(payload, reference)
    plan = validate_plan({"status": "answered", "reason_codes": [], "blocks": [block("risk", "high.volatility")]},
                         catalog, has_question=True)
    rendered = render(plan, selection, catalog)
    assert "high.warning.concentration_threshold_exceeded" in rendered["mandatory_fact_ids"]
    assert "low.warning" not in " ".join(rendered["mandatory_fact_ids"])  # warnings only for discussed candidates
    assert rendered["provenance"] in rendered["text"] and rendered["disclaimer"] in rendered["text"]
    assert "Limitations:" in rendered["text"] and "synthetic://" not in rendered["text"]


def test_concepts_carry_no_measurements():
    assert all(not re.search(r"\d+\.\d+%|\d{2,}", text) for text in CONCEPTS.values())


@pytest.mark.parametrize("question,expected", [
    ("Will META rise next month?", True), ("What is the price target for NVDA?", True),
    ("Should I buy AAPL right now?", True), ("Which is less volatile, Conservative or Growth?", False),
    ("Why is META in Balanced and will it rise next month?", False), (None, False),
])
def test_forecast_only(question, expected):
    assert forecast_only(question) is expected


def test_deterministic_routing_for_brief_examples(payload, reference):
    selection, catalog, news = setup(payload, reference)
    plan = deterministic_plan("Why is META in Balanced, and how much would go to it?", selection, catalog, [], news,
                              reference)
    assert plan["status"] == "partial" and plan["reason_codes"] == ["missing_allocation"]
    assert plan["blocks"][0] == block("holding", "medium.meta.weight", "medium.method", "medium.meta.risk_share")
    assert deterministic_plan("Why so much?", selection, catalog, [], news, reference)["status"] == \
        "clarification_required"
    comparison = deterministic_plan("Which is less volatile, Conservative or Growth?", selection, catalog, [], news,
                                    reference)
    assert comparison == {"status": "answered", "reason_codes": [],
                          "blocks": [block("comparison", "compare.volatility.low.high")]}
    assert deterministic_plan("Will META rise next month?", selection, catalog, [], news, reference)["status"] == \
        "unsupported"


def test_infeasible_never_presents_illustration_as_meeting_limits(payload, reference):
    selection, catalog, news = setup(payload, reference, preferences=Preferences("balanced", 0.05, None))
    plan = validate_plan(deterministic_plan("How risky is my portfolio?", selection, catalog, [], news, reference),
                         catalog, has_question=True)
    rendered = render(plan, selection, catalog)
    assert "selection.infeasible" in rendered["mandatory_fact_ids"]
    assert any(i.endswith("max_volatility") for i in rendered["mandatory_fact_ids"])
    assert "Illustration only" in rendered["text"] and "highlighted because" not in rendered["text"]


def test_same_looking_profiles_route_to_comparison(payload, reference):
    selection, catalog, news = setup(payload, reference)
    plan = deterministic_plan("Why do Conservative and Growth look the same?", selection, catalog, [], news, reference)
    assert plan["status"] == "answered"
    assert plan["blocks"] == [block("comparison", "compare.volatility.low.high")]


def test_prompt_lists_exactly_the_allowed_fact_kinds():
    import re
    from review.llm import system_prompt
    from review.synthesis import ALLOWED
    listed = dict(re.findall(r"^- (\w+): ([\w, ]+)$", system_prompt("synthesis"), re.M))
    assert {t: set(k.split(", ")) for t, k in listed.items() if t in ALLOWED} == ALLOWED
