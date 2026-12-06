"""Risk Agent: deterministic historical risk facts bound to candidates, tickers and sectors."""

from __future__ import annotations

import re
from itertools import combinations
from typing import Any

import numpy as np

from agent.explainer import WARNINGS
from agent.profiles import CONCENTRATION_THRESHOLD, MATERIAL_WEIGHT_THRESHOLD
from analytics.breakdown import breakdown
from src.portfolio import calculate_portfolio_volatility


METHODS = {
    "volatility": "Annualized standard deviation of historical daily portfolio returns: sqrt(w'Σw) with the "
                  "sample covariance of daily simple returns x 252 (src.portfolio). Describes variability in "
                  "the sample, not a maximum loss or a forecast.",
    "expected_return": "Historical arithmetic mean daily return x 252, weighted by the target weights "
                       "(src.portfolio). A summary of the sample, not a prediction.",
    "sharpe_ratio": "(Historical expected return - risk-free rate) / volatility (src.portfolio).",
    "concentration": f"Largest single target weight, compared with the {CONCENTRATION_THRESHOLD:.0%} "
                     "concentration threshold (agent.profiles).",
    "diversification": f"Holdings above the {MATERIAL_WEIGHT_THRESHOLD:.0%} material-weight threshold, and the "
                       "effective number of holdings 1 / sum(w_i^2).",
    "exposure": "Target weight: the share of the portfolio's value placed in the holding.",
    "risk_share": "Share of historical portfolio variance: w_i (Σw)_i / (w'Σw). Shares sum to 100% and can "
                  "differ from the weight, because co-movement with the other holdings matters.",
    "sector": "Sum of target weights by display group (analytics.breakdown, static reference classification).",
    "warning": "Diagnostic from the existing selector (agent.profiles / agent.preferences).",
    "unmet_limit": "The illustration point's historical metric compared with your stated limit.",
    "comparison": "Difference between two candidates' historical metrics from the same snapshot.",
}
METRIC_NAMES = {"volatility": "historical annual volatility", "expected_return": "historical annual expected return",
                "sharpe_ratio": "historical Sharpe ratio"}
LIMIT_NAMES = {"max_volatility": "maximum annual volatility", "min_expected_return": "minimum historical expected return"}
ILLUSTRATION = "Illustration only (does not meet your limits): "


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _fact(fid: str, kind: str, candidate: dict, method: str, text: str, **scope: Any) -> dict[str, Any]:
    prefix = ILLUSTRATION if candidate["kind"] == "illustration" else ""
    fact = {"id": fid, "kind": kind, "candidate_id": candidate["id"], "method": METHODS[method],
            "text": prefix + text}
    fact.update({key: value for key, value in scope.items() if value is not None})
    return fact


def _covariance(payload: dict[str, Any]) -> np.ndarray:
    assets = payload["metadata"]["assets"]
    return np.array([[payload["annual_covariance"][a][b] for b in assets] for a in assets], dtype=float)


def candidate_risk(candidate: dict, payload: dict[str, Any], reference: dict[str, dict[str, str]],
                   preferences: dict | None) -> list[dict[str, Any]]:
    assets = payload["metadata"]["assets"]
    covariance = _covariance(payload)
    weights = np.array([candidate["weights"][t] for t in assets], dtype=float)
    label, key = candidate["label"], candidate["key"]

    volatility = calculate_portfolio_volatility(weights, covariance.tolist())
    if not np.isclose(volatility, candidate["volatility"], rtol=1e-8, atol=1e-10):
        raise RuntimeError("Candidate volatility does not match its weights.")
    facts = [
        _fact(f"{key}.volatility", "risk", candidate, "volatility",
              f"{label} has historical annual volatility of {candidate['volatility']:.2%}.",
              metric="volatility", value=candidate["volatility"]),
        _fact(f"{key}.expected_return", "metric", candidate, "expected_return",
              f"{label} has a historical annual expected return of {candidate['expected_return']:.2%}.",
              metric="expected_return", value=candidate["expected_return"]),
        _fact(f"{key}.sharpe_ratio", "metric", candidate, "sharpe_ratio",
              f"{label} has a historical Sharpe ratio of {candidate['sharpe_ratio']:.2f}.",
              metric="sharpe_ratio", value=candidate["sharpe_ratio"]),
    ]
    top = int(np.argmax(weights))
    concentrated = candidate["diversification"]["concentrated_assets"]
    facts.append(_fact(
        f"{key}.concentration", "risk", candidate, "concentration",
        f"{label}'s largest holding is {assets[top]} at {weights[top]:.2%}; "
        + (f"{', '.join(concentrated)} exceed{'s' if len(concentrated) == 1 else ''} the "
           f"{CONCENTRATION_THRESHOLD:.0%} concentration threshold."
           if concentrated else f"no holding exceeds the {CONCENTRATION_THRESHOLD:.0%} concentration threshold."),
        metric="max_weight", value=float(weights[top])))
    effective = float(1.0 / np.sum(weights ** 2))
    material = [t for t, w in zip(assets, weights) if w > MATERIAL_WEIGHT_THRESHOLD]
    minor = [t for t, w in zip(assets, weights) if 0 < w <= MATERIAL_WEIGHT_THRESHOLD]
    facts.append(_fact(
        f"{key}.diversification", "risk", candidate, "diversification",
        f"{label} has {len(material)} holdings above {MATERIAL_WEIGHT_THRESHOLD:.0%} and an effective number of "
        f"holdings of {effective:.2f}" + (f"; {', '.join(minor)} carr{'ies' if len(minor) == 1 else 'y'} 1% or less."
                                           if minor else "."),
        metric="effective_n", value=effective))

    variance = float(weights @ covariance @ weights)
    shares = weights * (covariance @ weights) / variance
    for ticker, weight, share in zip(assets, weights, shares):
        if weight <= MATERIAL_WEIGHT_THRESHOLD:
            continue
        name = reference[ticker]["name"]
        facts.append(_fact(
            f"{key}.{ticker.lower()}.weight", "holding", candidate, "exposure",
            f"In {label}, {ticker} ({name}) has a target weight of {weight:.2%}, the share of the portfolio's "
            "value placed in it.", ticker=ticker, metric="weight", value=float(weight)))
        facts.append(_fact(
            f"{key}.{ticker.lower()}.risk_share", "risk", candidate, "risk_share",
            f"In {label}, {ticker} accounts for {share:.2%} of historical portfolio variance "
            f"(its weight is {weight:.2%}).", ticker=ticker, metric="risk_share", value=float(share)))

    for group in breakdown(candidate["weights"], reference)["by_group"]:
        if group["weight"] <= 0:
            continue
        facts.append(_fact(
            f"{key}.sector.{slug(group['group'])}", "risk", candidate, "sector",
            f"In {label}, the {group['group']} group holds {group['weight']:.2%} "
            f"({', '.join(group['tickers'])}).", sector=group["group"], metric="sector_weight",
            value=float(group["weight"])))

    for code in candidate["warnings"]:
        facts.append(_fact(f"{key}.warning.{code}", "warning", candidate, "warning",
                           f"{label}: {WARNINGS.get(code, code.replace('_', ' '))}", warning=code))
    for unmet in candidate["unmet_limits"]:
        is_vol = unmet["limit"] == "max_volatility"
        facts.append(_fact(
            f"{key}.unmet.{unmet['limit']}", "preference_breach", candidate, "unmet_limit",
            f"Your {LIMIT_NAMES[unmet['limit']]} is {unmet['requested']:.2%}; this point's "
            f"{'volatility' if is_vol else 'historical expected return'} is {unmet['candidate_value']:.2%}, "
            f"so it {'exceeds' if is_vol else 'falls short of'} the limit.",
            metric=unmet["limit"], value=unmet["candidate_value"]))
    return facts


def comparisons(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pairwise comparisons that name both candidates and the metric."""
    shown = [c for c in candidates if c["kind"] != "illustration"]
    facts = []
    for a, b in combinations(shown, 2):
        for metric, name in METRIC_NAMES.items():
            va, vb = a[metric], b[metric]
            fmt = (lambda v: f"{v:.2f}") if metric == "sharpe_ratio" else (lambda v: f"{v:.2%}")
            if a["frontier_index"] == b["frontier_index"]:
                verdict = f"{a['label']} and {b['label']} share the same frontier point, so their {name} is identical"
            else:
                higher, lower = (a, b) if va > vb else (b, a)
                diff = abs(va - vb)
                gap = f"{diff:.2f}" if metric == "sharpe_ratio" else f"{diff * 100:.2f} percentage points"
                verdict = f"{higher['label']} is higher than {lower['label']} by {gap}"
            facts.append({
                "id": f"compare.{metric}.{a['key']}.{b['key']}", "kind": "comparison",
                "candidates": [a["id"], b["id"]], "metric": metric, "method": METHODS["comparison"],
                "values": {a["id"]: va, b["id"]: vb},
                "text": f"{name.capitalize()}: {a['label']} {fmt(va)} vs {b['label']} {fmt(vb)}; {verdict}.",
            })
    return facts


def assess_risk(selection: dict[str, Any], payload: dict[str, Any],
                reference: dict[str, dict[str, str]]) -> dict[str, Any]:
    return {
        "by_candidate": {c["id"]: candidate_risk(c, payload, reference, selection["preferences"])
                         for c in selection["candidates"]},
        "comparisons": comparisons(selection["candidates"]),
        "methods": METHODS,
    }
