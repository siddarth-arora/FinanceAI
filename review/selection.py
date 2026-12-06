"""Portfolio Selection Agent: deterministic, wraps the existing selectors unchanged."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from agent.allocation import allocate_amount, allocate_frontier_point
from agent.explainer import BUCKET_ROLES, RULES
from agent.preferences import TOLERANCE, select_buckets
from agent.profiles import DISCLAIMER
from agent.tools import AnalysisTools
from review.contracts import (BUCKET_LABELS, PROFILE_LABELS, PROFILE_NAMES, ReviewRequest, candidate_id,
                              snapshot_id)


def _candidate(kind: str, name: str, label: str, point: dict[str, Any], *, snapshot: str,
               inputs: dict[str, Any], rule: str, rule_text: str, warnings: list[str],
               overlaps: list[str], diversification: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": candidate_id(kind, name, point["frontier_index"], snapshot, inputs),
        "key": name, "label": label, "kind": kind, "name": name,
        "frontier_index": point["frontier_index"],
        "weights": deepcopy(point["weights"]),
        "expected_return": point["expected_return"], "volatility": point["volatility"],
        "variance": point["variance"], "sharpe_ratio": point["sharpe_ratio"],
        "selection": {"rule": rule, "description": rule_text},
        "warnings": list(warnings), "overlaps_with": list(overlaps),
        "diversification": deepcopy(diversification),
        "highlighted": False, "meets_limits": None, "unmet_limits": [],
    }


def _unmet_limits(point: dict[str, Any], preferences: dict[str, Any]) -> list[dict[str, Any]]:
    unmet = []
    if preferences["max_volatility"] is not None and point["volatility"] > preferences["max_volatility"] + TOLERANCE:
        unmet.append({"limit": "max_volatility", "requested": preferences["max_volatility"],
                      "candidate_value": point["volatility"]})
    if (preferences["min_expected_return"] is not None
            and point["expected_return"] < preferences["min_expected_return"] - TOLERANCE):
        unmet.append({"limit": "min_expected_return", "requested": preferences["min_expected_return"],
                      "candidate_value": point["expected_return"]})
    return unmet


def select_candidates(payload: dict[str, Any], request: ReviewRequest) -> dict[str, Any]:
    """Return candidates, the selection rule, feasibility and an optional allocation.

    Fixed profiles are used when no preferences were supplied; otherwise the
    existing bucket rules. Weights and metrics are the selectors' unchanged
    output. An infeasible window yields only the closest point, marked as an
    illustration: it is never highlighted and never allocated.
    """
    tools = AnalysisTools(payload)
    snapshot = snapshot_id(payload)
    inputs = request.selection_inputs()
    metadata = tools.get_metadata()
    candidates: list[dict[str, Any]] = []
    status, reason, preferences, frontier_range, window = "ok", None, None, None, None

    if request.preferences is None:
        for name in PROFILE_NAMES:
            profile = tools.get_profile(name)
            point = {**profile, "frontier_index": profile["selection"]["frontier_index"]}
            candidates.append(_candidate(
                "profile", name, PROFILE_LABELS[name], point, snapshot=snapshot, inputs=inputs,
                rule=profile["selection"]["rule"], rule_text=RULES[name], warnings=profile["warnings"],
                overlaps=profile["selection"]["overlaps_with"], diversification=profile["diversification"]))
        rule = "fixed_profiles"
    else:
        result = select_buckets(tools, request.preferences)
        preferences, frontier_range, window = result["preferences"], result["frontier_range"], result["window"]
        rule = "preference_buckets"
        if result["status"] == "ok":
            for name, bucket in result["buckets"].items():
                role = BUCKET_ROLES[name]
                candidate = _candidate(
                    "bucket", name, BUCKET_LABELS[name], bucket, snapshot=snapshot, inputs=inputs,
                    rule=f"bucket_{name}", rule_text=f"{BUCKET_LABELS[name]} is {role}.",
                    warnings=bucket["warnings"], overlaps=bucket["overlaps_with"],
                    diversification=bucket["diversification"])
                candidate["meets_limits"] = True
                candidate["highlighted"] = name == result["recommended"]
                candidates.append(candidate)
        else:
            status, reason = "infeasible", result["reason"]
            closest = result["closest"]
            candidate = _candidate(
                "illustration", "closest", "Closest point (illustration)", closest, snapshot=snapshot,
                inputs=inputs, rule="closest_frontier_point",
                rule_text="The closest sampled frontier point, shown only as an illustration; it does not "
                          "meet your limits.",
                warnings=closest["warnings"], overlaps=[], diversification=closest["diversification"])
            candidate["meets_limits"] = False
            candidate["unmet_limits"] = _unmet_limits(closest, preferences)
            candidates.append(candidate)

    highlighted = next((c["id"] for c in candidates if c["highlighted"]), None)
    target = resolve_allocation_target(candidates, request)
    allocation = None
    if target is not None and request.amount is not None:
        allocation = _allocate(payload, request, target)
    return {
        "status": status, "reason": reason, "rule": rule, "preferences": preferences,
        "frontier_range": frontier_range, "window": window, "candidates": candidates,
        "highlighted_candidate_id": highlighted,
        "allocation_target_id": target["id"] if target else None,
        "allocation": allocation, "snapshot_id": snapshot, "selection_inputs": inputs,
        "metadata": metadata, "disclaimer": DISCLAIMER,
    }


def resolve_allocation_target(candidates: list[dict[str, Any]], request: ReviewRequest) -> dict | None:
    """Resolve a profile name or candidate ID; a stale or invalid choice is a domain error."""
    target = request.allocation_target
    if target is None:
        return None
    if target in PROFILE_NAMES:
        if request.preferences is not None:
            raise ValueError("Profile names apply only without preferences; choose a returned candidate ID.")
        return next(c for c in candidates if c["key"] == target)
    match = next((c for c in candidates if c["id"] == target), None)
    if match is None:
        raise ValueError("Allocation choice does not match this review's candidates; request a new review.")
    if match["kind"] == "illustration":
        raise ValueError("The closest point is an illustration that does not meet your limits; it cannot be allocated.")
    return match


def _allocate(payload: dict[str, Any], request: ReviewRequest, target: dict[str, Any]) -> dict[str, Any]:
    if target["kind"] == "profile":
        result = allocate_amount(request.amount, request.currency, payload, target["key"]).to_dict()
        allocation = {key: result[key] for key in ("mode", "amount", "currency", "target_amounts",
                                                   "numerical_residual", "display", "notice")}
        allocation["weights"] = result["target_profile"]["weights"]
        allocation["frontier_index"] = result["target_profile"]["selection"]["frontier_index"]
    else:
        allocation = allocate_frontier_point(request.amount, request.currency, payload, target["frontier_index"])
    if allocation["weights"] != target["weights"]:
        raise RuntimeError("Allocation weights diverged from the selected candidate.")
    return {"candidate_id": target["id"], **allocation}
