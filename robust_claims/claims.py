"""A closed, typed language of explanation claims about a portfolio analysis.

Every claim is a deterministic predicate over an ``AnalysisState``. The same
predicate is evaluated

* on the estimated analysis (semantic truth, the check numeric grounding misses),
* on each resampled analysis (robustness score), and
* on the future: either the analysis re-estimated later (``persistence`` target,
  for statements about what the optimiser chose) or the realised moments of the
  next holding period with the weights held fixed (``realised`` target, for
  statements about risk and return).

Claim kinds and their families:

=========================  ==========  ===========  =======================================
kind                       args        family       statement
=========================  ==========  ===========  =======================================
largest_holding            p, i        allocation   i has the largest weight in p
holds                      p, i        allocation   p holds at least 1% in i
excludes                   p, i        allocation   p holds less than 1% in i
concentrated               p           allocation   some weight in p is at least 40%
diversified                p           allocation   every weight in p is below 40%
less_volatile              p, q        risk         p is less volatile than q
largest_risk_contributor   p, i        risk         i contributes most of p's variance
below_least_volatile       p           risk         p is less volatile than every asset
asset_less_volatile        i, j        risk         asset i is less volatile than asset j
higher_return              p, q        return       p has a higher mean return than q
higher_sharpe              p, q        return       p has a higher Sharpe ratio than q
beats_risk_free            p           return       p's mean return exceeds the risk-free rate
trails_risk_free           p           return       p's mean return is below the risk-free rate
asset_higher_return        i, j        return       asset i has a higher mean return than j
=========================  ==========  ===========  =======================================

Thresholds follow the system's profile diagnostics (agent.profiles).
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

from agent.profiles import CONCENTRATION_THRESHOLD, MATERIAL_WEIGHT_THRESHOLD
from robust_claims.analysis import OPTIMISED, PORTFOLIOS, AnalysisState

FAMILY = {
    "largest_holding": "allocation", "holds": "allocation", "excludes": "allocation",
    "concentrated": "allocation", "diversified": "allocation",
    "less_volatile": "risk", "largest_risk_contributor": "risk",
    "below_least_volatile": "risk", "asset_less_volatile": "risk",
    "higher_return": "return", "higher_sharpe": "return", "beats_risk_free": "return",
    "trails_risk_free": "return", "asset_higher_return": "return",
}
TARGET = {"allocation": "persistence", "risk": "realised", "return": "realised"}
FAMILIES = ("allocation", "risk", "return")
PORTFOLIO_NAMES = {"EW": "the equal-weight portfolio", "GMV": "the minimum-variance portfolio",
                   "MS": "the maximum-Sharpe portfolio"}
# Kinds whose arguments are asset tickers rather than portfolios (after the first).
ASSET_LEVEL = {"asset_less_volatile", "asset_higher_return"}


@dataclass(frozen=True, order=True)
class Claim:
    kind: str
    args: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.kind not in FAMILY:
            raise ValueError(f"Unknown claim kind {self.kind!r}.")

    @property
    def family(self) -> str:
        return FAMILY[self.kind]

    @property
    def target(self) -> str:
        return TARGET[self.family]

    @property
    def level(self) -> str:
        """'asset' for pairwise asset statements, else 'portfolio'."""
        return "asset" if self.kind in ASSET_LEVEL else "portfolio"

    @property
    def key(self) -> str:
        return f"{self.kind}({','.join(self.args)})"

    @classmethod
    def from_key(cls, key: str) -> "Claim":
        kind, rest = key.split("(", 1)
        args = tuple(a for a in rest.rstrip(")").split(",") if a)
        return cls(kind, args)

    def statement(self) -> str:
        """Plain-English sentence, written by Python, never by a model."""
        a = self.args
        name = PORTFOLIO_NAMES.get
        templates = {
            "largest_holding": lambda: f"{a[1]} has the largest weight in {name(a[0])}.",
            "holds": lambda: f"{name(a[0]).capitalize()} holds at least 1% in {a[1]}.",
            "excludes": lambda: f"{name(a[0]).capitalize()} holds less than 1% in {a[1]}.",
            "concentrated": lambda: f"{name(a[0]).capitalize()} puts at least 40% in a single asset.",
            "diversified": lambda: f"{name(a[0]).capitalize()} keeps every weight below 40%.",
            "less_volatile": lambda: f"{name(a[0]).capitalize()} is less volatile than {name(a[1])}.",
            "largest_risk_contributor": lambda: f"{a[1]} contributes the largest share of the variance of {name(a[0])}.",
            "below_least_volatile": lambda: f"{name(a[0]).capitalize()} is less volatile than every individual asset.",
            "asset_less_volatile": lambda: f"{a[0]} is less volatile than {a[1]}.",
            "higher_return": lambda: f"{name(a[0]).capitalize()} has a higher historical mean return than {name(a[1])}.",
            "higher_sharpe": lambda: f"{name(a[0]).capitalize()} has a higher Sharpe ratio than {name(a[1])}.",
            "beats_risk_free": lambda: f"{name(a[0]).capitalize()} has a historical mean return above the risk-free rate.",
            "trails_risk_free": lambda: f"{name(a[0]).capitalize()} has a historical mean return below the risk-free rate.",
            "asset_higher_return": lambda: f"{a[0]} has a higher historical mean return than {a[1]}.",
        }
        return templates[self.kind]()


def holds(claim: Claim, state: AnalysisState) -> bool | None:
    """Truth of ``claim`` in ``state``; None when it is undefined there."""
    k, a = claim.kind, claim.args
    idx = {asset: n for n, asset in enumerate(state.assets)}
    if k in ("largest_holding", "holds", "excludes", "concentrated", "diversified"):
        w = state.weights.get(a[0])
        if w is None:
            return None
        if k == "largest_holding":
            return bool(int(np.argmax(w)) == idx[a[1]])
        if k == "holds":
            return bool(w[idx[a[1]]] >= MATERIAL_WEIGHT_THRESHOLD)
        if k == "excludes":
            return bool(w[idx[a[1]]] < MATERIAL_WEIGHT_THRESHOLD)
        top = float(np.max(w))
        return bool(top >= CONCENTRATION_THRESHOLD) if k == "concentrated" else bool(top < CONCENTRATION_THRESHOLD)
    if k == "less_volatile":
        return _compare(state.port_vol(a[0]), state.port_vol(a[1]), less=True)
    if k == "higher_return":
        return _compare(state.port_return(a[0]), state.port_return(a[1]), less=False)
    if k == "higher_sharpe":
        return _compare(state.port_sharpe(a[0]), state.port_sharpe(a[1]), less=False)
    if k in ("beats_risk_free", "trails_risk_free"):
        r = state.port_return(a[0])
        if r is None:
            return None
        return bool(r > state.rf) if k == "beats_risk_free" else bool(r < state.rf)
    if k == "largest_risk_contributor":
        rc = state.risk_contributions(a[0])
        return None if rc is None else bool(int(np.argmax(rc)) == idx[a[1]])
    if k == "below_least_volatile":
        v = state.port_vol(a[0])
        return None if v is None else bool(v < float(np.min(state.asset_vol)))
    if k == "asset_less_volatile":
        return bool(state.asset_vol[idx[a[0]]] < state.asset_vol[idx[a[1]]])
    if k == "asset_higher_return":
        return bool(state.mu[idx[a[0]]] > state.mu[idx[a[1]]])
    raise AssertionError(k)


def _compare(x: float | None, y: float | None, *, less: bool) -> bool | None:
    if x is None or y is None:
        return None
    return bool(x < y) if less else bool(x > y)


def catalogue(state: AnalysisState, portfolios: tuple[str, ...] = PORTFOLIOS) -> list[Claim]:
    """All claims of the language that are true in ``state`` (the explainable set).

    For every template the in-sample-true instance is emitted: the argmax for
    superlatives, the true direction for comparisons, and the true member of
    each complementary pair (holds/excludes, concentrated/diversified,
    beats/trails). Portfolios whose solve failed contribute no claims.
    """
    out: list[Claim] = []
    ok = tuple(p for p in portfolios if state.weights.get(p) is not None)
    opt = tuple(p for p in ok if p in OPTIMISED)
    assets = state.assets
    for p in opt:
        w = state.weights[p]
        out.append(Claim("largest_holding", (p, assets[int(np.argmax(w))])))
        for i, asset in enumerate(assets):
            out.append(Claim("holds" if w[i] >= MATERIAL_WEIGHT_THRESHOLD else "excludes", (p, asset)))
        out.append(Claim("concentrated" if np.max(w) >= CONCENTRATION_THRESHOLD else "diversified", (p,)))
    for p, q in combinations(ok, 2):
        out.append(_oriented("less_volatile", p, q, state.port_vol(p), state.port_vol(q), less=True))
        out.append(_oriented("higher_return", p, q, state.port_return(p), state.port_return(q), less=False))
        sp, sq = state.port_sharpe(p), state.port_sharpe(q)
        if sp is not None and sq is not None:
            out.append(_oriented("higher_sharpe", p, q, sp, sq, less=False))
    for p in ok:
        rc = state.risk_contributions(p)
        if rc is not None:
            out.append(Claim("largest_risk_contributor", (p, assets[int(np.argmax(rc))])))
        r = state.port_return(p)
        out.append(Claim("beats_risk_free" if r > state.rf else "trails_risk_free", (p,)))
    if "GMV" in ok and state.port_vol("GMV") < float(np.min(state.asset_vol)):
        out.append(Claim("below_least_volatile", ("GMV",)))
    for i, j in combinations(range(len(assets)), 2):
        vi, vj = state.asset_vol[i], state.asset_vol[j]
        out.append(Claim("asset_less_volatile", (assets[i], assets[j]) if vi < vj else (assets[j], assets[i])))
        mi, mj = state.mu[i], state.mu[j]
        out.append(Claim("asset_higher_return", (assets[i], assets[j]) if mi > mj else (assets[j], assets[i])))
    return out


def _oriented(kind: str, p: str, q: str, x: float, y: float, *, less: bool) -> Claim:
    first = (x < y) if less else (x > y)
    return Claim(kind, (p, q) if first else (q, p))


def counterfactuals(claim: Claim, assets: tuple[str, ...]) -> list[Claim]:
    """Same-template claims that contradict ``claim`` (used for fault injection).

    Superlatives swap the named asset, comparisons reverse their arguments, and
    complementary kinds switch to their complement.
    """
    k, a = claim.kind, claim.args
    if k in ("largest_holding", "largest_risk_contributor"):
        return [Claim(k, (a[0], x)) for x in assets if x != a[1]]
    if k in ("less_volatile", "higher_return", "higher_sharpe", "asset_less_volatile", "asset_higher_return"):
        return [Claim(k, (a[1], a[0]))]
    complement = {"holds": "excludes", "excludes": "holds", "concentrated": "diversified",
                  "diversified": "concentrated", "beats_risk_free": "trails_risk_free",
                  "trails_risk_free": "beats_risk_free"}
    if k in complement:
        return [Claim(complement[k], a)]
    return []  # below_least_volatile has no same-template contradiction
