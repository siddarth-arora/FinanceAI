from decimal import Decimal

import pytest

from agent.allocation import allocate_amount, allocate_frontier_point
from agent.preferences import Preferences, select_buckets
from agent.profiles import select_profiles
from agent.tools import AnalysisTools
from review.contracts import ReviewRequest
from review.risk import assess_risk
from review.selection import select_candidates


def test_fixed_profiles_are_passed_through_unchanged(payload):
    selection = select_candidates(payload, ReviewRequest())
    profiles = select_profiles(payload)
    assert selection["rule"] == "fixed_profiles" and selection["highlighted_candidate_id"] is None
    for candidate in selection["candidates"]:
        profile = profiles[candidate["key"]]
        assert candidate["weights"] == profile.weights
        assert candidate["volatility"] == profile.volatility
        assert candidate["sharpe_ratio"] == profile.sharpe_ratio
        assert candidate["frontier_index"] == profile.selection["frontier_index"]
        assert candidate["warnings"] == profile.warnings


def test_buckets_match_existing_selector_and_highlight_emphasis(payload):
    prefs = Preferences("higher_return", None, 0.1)
    selection = select_candidates(payload, ReviewRequest(preferences=prefs))
    buckets = select_buckets(AnalysisTools(payload), prefs)
    assert [c["key"] for c in selection["candidates"]] == list(buckets["buckets"])
    for candidate in selection["candidates"]:
        assert candidate["weights"] == buckets["buckets"][candidate["key"]]["weights"]
        assert candidate["highlighted"] is (candidate["key"] == "growth")
    assert selection["highlighted_candidate_id"].startswith("bucket.growth.")


def test_candidate_ids_are_bound_to_snapshot_and_inputs(payload):
    a = select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", 0.2, None)))
    b = select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", 0.3, None)))
    assert a["candidates"][0]["id"] != b["candidates"][0]["id"]
    stale = a["highlighted_candidate_id"]
    with pytest.raises(ValueError, match="does not match"):
        select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", 0.3, None),
                                                 allocation_target=stale, amount="100"))
    changed = dict(payload, metadata={**payload["metadata"], "end_date": "2099-01-01"})
    c = select_candidates(changed, ReviewRequest(preferences=Preferences("balanced", 0.2, None)))
    assert c["highlighted_candidate_id"] != stale


def test_infeasible_window_returns_unallocatable_illustration(payload):
    request = ReviewRequest(preferences=Preferences("balanced", 0.05, None))
    selection = select_candidates(payload, request)
    assert selection["status"] == "infeasible" and selection["reason"] == "risk_ceiling_below_frontier"
    (closest,) = selection["candidates"]
    assert closest["kind"] == "illustration" and not closest["highlighted"] and closest["meets_limits"] is False
    assert closest["unmet_limits"][0]["limit"] == "max_volatility"
    assert selection["highlighted_candidate_id"] is None and selection["allocation"] is None
    with pytest.raises(ValueError, match="illustration"):
        select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", 0.05, None),
                                                 allocation_target=closest["id"], amount="100"))


def test_profile_name_requires_fixed_mode(payload):
    with pytest.raises(ValueError, match="Profile names apply only"):
        select_candidates(payload, ReviewRequest(preferences=Preferences(), allocation_target="low", amount="1"))


def test_profile_allocation_equals_existing_allocate_amount(payload):
    selection = select_candidates(payload, ReviewRequest(allocation_target="medium", amount="12345.67",
                                                         currency="INR"))
    expected = allocate_amount("12345.67", "INR", payload, "medium").to_dict()
    allocation = selection["allocation"]
    assert allocation["target_amounts"] == expected["target_amounts"]
    assert allocation["display"] == expected["display"]
    assert allocation["weights"] == expected["target_profile"]["weights"]


def test_bucket_allocation_uses_exact_budget_times_weight(payload):
    prefs = Preferences("balanced", 0.2, None)
    first = select_candidates(payload, ReviewRequest(preferences=prefs))
    target = first["highlighted_candidate_id"]
    selection = select_candidates(payload, ReviewRequest(preferences=prefs, allocation_target=target,
                                                         amount="1000.01"))
    allocation = selection["allocation"]
    candidate = next(c for c in selection["candidates"] if c["id"] == target)
    assert allocation["candidate_id"] == target and allocation["weights"] == candidate["weights"]
    for ticker, weight in candidate["weights"].items():
        assert Decimal(allocation["target_amounts"][ticker]) == Decimal("1000.01") * Decimal(str(weight))
    assert allocation["display"]["total"] == "1000.01"
    assert allocate_frontier_point("1000.01", "USD", payload, candidate["frontier_index"]) == {
        key: value for key, value in allocation.items() if key != "candidate_id"}


def test_amount_without_target_computes_no_allocation(payload):
    assert select_candidates(payload, ReviewRequest(amount="100"))["allocation"] is None


def test_risk_facts_are_scoped_and_consistent(payload, reference):
    selection = select_candidates(payload, ReviewRequest())
    risk = assess_risk(selection, payload, reference)
    for candidate in selection["candidates"]:
        facts = risk["by_candidate"][candidate["id"]]
        assert all(f["candidate_id"] == candidate["id"] and f["method"] for f in facts)
        shares = [f["value"] for f in facts if f["id"].endswith(".risk_share")]
        material = [t for t, w in candidate["weights"].items() if w > 0.01]
        assert len(shares) == len(material)
        sectors = [f["value"] for f in facts if ".sector." in f["id"]]
        assert sum(sectors) == pytest.approx(1.0, abs=1e-9)
        vol = next(f for f in facts if f["id"] == f"{candidate['key']}.volatility")
        assert vol["value"] == candidate["volatility"]
        # Weight and contribution to variance are separate, separately labelled facts.
        for ticker in material:
            weight = next(f for f in facts if f["id"] == f"{candidate['key']}.{ticker.lower()}.weight")
            share = next(f for f in facts if f["id"] == f"{candidate['key']}.{ticker.lower()}.risk_share")
            assert weight["kind"] == "holding" and share["kind"] == "risk"
            assert "variance" in share["text"] and "variance" not in weight["text"]


def test_risk_shares_of_full_portfolio_sum_to_one(payload, reference):
    selection = select_candidates(payload, ReviewRequest())
    conservative = selection["candidates"][0]  # holds all ten tickers above 1% in this snapshot
    facts = assess_risk(selection, payload, reference)["by_candidate"][conservative["id"]]
    shares = [f["value"] for f in facts if f["id"].endswith(".risk_share")]
    assert len(shares) == 10 and sum(shares) == pytest.approx(1.0, abs=1e-9)


def test_comparisons_name_both_candidates_and_metric(payload, reference):
    selection = select_candidates(payload, ReviewRequest())
    comparisons = assess_risk(selection, payload, reference)["comparisons"]
    assert len(comparisons) == 3 * 3
    for fact in comparisons:
        a, b = fact["candidates"]
        labels = {c["id"]: c["label"] for c in selection["candidates"]}
        assert labels[a] in fact["text"] and labels[b] in fact["text"] and fact["metric"] in fact["id"]


def test_overlapping_candidates_compare_as_identical(payload, reference):
    selection = select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", 0.15, 0.4)))
    comparisons = assess_risk(selection, payload, reference)["comparisons"]
    same = next(f for f in comparisons if f["id"] == "compare.volatility.conservative.balanced")
    assert "share the same frontier point" in same["text"]
    conservative = selection["candidates"][0]
    assert "overlapping_profiles" in conservative["warnings"] and conservative["overlaps_with"] == ["balanced"]


def test_infeasible_risk_reports_unmet_limit(payload, reference):
    selection = select_candidates(payload, ReviewRequest(preferences=Preferences("balanced", None, 5.0)))
    facts = assess_risk(selection, payload, reference)["by_candidate"][selection["candidates"][0]["id"]]
    breach = next(f for f in facts if f["kind"] == "preference_breach")
    assert breach["metric"] == "min_expected_return" and breach["text"].startswith("Illustration only")
    assert assess_risk(selection, payload, reference)["comparisons"] == []
