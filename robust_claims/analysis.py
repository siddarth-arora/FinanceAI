"""Analysis state: the estimated quantities that explanation claims talk about.

``analyse`` turns a window of daily simple returns into annualised historical
means, the annualised sample covariance and three portfolios:

* ``EW``  equal weight (1/N), no estimation;
* ``GMV`` global minimum variance, solved by ``src.optimizer`` unchanged;
* ``MS``  maximum Sharpe ratio, solved by ``src.optimizer`` unchanged.

GMV is the system's low profile; the medium profile is the sampled frontier
point nearest MS. The estimators are the baseline's (arithmetic daily mean and
N-1 sample covariance, both x252); ``tests/robust_claims`` asserts equality with
``src.returns``. Passing ``weights`` evaluates fixed portfolios on new data
without re-optimising, which the study uses for realised outcomes and for the
no-re-optimisation ablation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from robust_claims import TRADING_DAYS
from src.optimizer import optimize_global_minimum_variance, optimize_maximum_sharpe_ratio

PORTFOLIOS = ("EW", "GMV", "MS")
OPTIMISED = ("GMV", "MS")


@dataclass(frozen=True)
class AnalysisState:
    """Annualised estimates and portfolio weights for one return window.

    A portfolio whose solve failed has weight ``None``; every claim about it is
    then undefined in this state rather than silently false.
    """

    assets: tuple[str, ...]
    mu: np.ndarray
    cov: np.ndarray
    rf: float
    weights: dict[str, np.ndarray | None] = field(default_factory=dict)

    @cached_property
    def asset_vol(self) -> np.ndarray:
        return np.sqrt(np.clip(np.diag(self.cov), 0.0, None))

    @cached_property
    def asset_sharpe(self) -> np.ndarray:
        return (self.mu - self.rf) / self.asset_vol

    def port_return(self, p: str) -> float | None:
        w = self.weights.get(p)
        return None if w is None else float(w @ self.mu)

    def port_vol(self, p: str) -> float | None:
        w = self.weights.get(p)
        return None if w is None else float(np.sqrt(max(float(w @ self.cov @ w), 0.0)))

    def port_sharpe(self, p: str) -> float | None:
        r, v = self.port_return(p), self.port_vol(p)
        if r is None or v is None or v <= 0.0:
            return None
        return (r - self.rf) / v

    def risk_contributions(self, p: str) -> np.ndarray | None:
        """Euler risk contributions w_i (Sigma w)_i / (w' Sigma w); they sum to 1."""
        w = self.weights.get(p)
        if w is None:
            return None
        marginal = self.cov @ w
        total = float(w @ marginal)
        if total <= 0.0:
            return None
        return w * marginal / total


def annualised_moments(returns: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Arithmetic mean x252 and N-1 sample covariance x252 (baseline estimators)."""
    r = np.asarray(returns, dtype=float)
    if r.ndim != 2 or r.shape[0] < 3:
        raise ValueError(f"Need a (T>=3, N) return matrix; received {r.shape}.")
    return r.mean(axis=0) * TRADING_DAYS, np.cov(r, rowvar=False, ddof=1) * TRADING_DAYS


def solve_portfolios(mu: np.ndarray, cov: np.ndarray, rf: float,
                     portfolios: tuple[str, ...] = PORTFOLIOS) -> dict[str, np.ndarray | None]:
    """Weights from the unchanged baseline optimiser; failed solves map to None."""
    n = len(mu)
    weights: dict[str, np.ndarray | None] = {}
    for p in portfolios:
        try:
            if p == "EW":
                weights[p] = np.full(n, 1.0 / n)
            elif p == "GMV":
                weights[p] = np.asarray(optimize_global_minimum_variance(cov).x, dtype=float)
            elif p == "MS":
                weights[p] = np.asarray(optimize_maximum_sharpe_ratio(mu, cov, rf).x, dtype=float)
            else:
                raise ValueError(f"Unknown portfolio {p!r}.")
        except (RuntimeError, ValueError) as error:
            if isinstance(error, ValueError) and str(error).startswith("Unknown portfolio"):
                raise
            weights[p] = None
    return weights


def analyse(returns: np.ndarray, rf_daily: np.ndarray | float, assets: tuple[str, ...],
            weights: dict[str, np.ndarray | None] | None = None,
            portfolios: tuple[str, ...] = PORTFOLIOS) -> AnalysisState:
    """Estimate the analysis state of one window.

    ``rf_daily`` is the daily risk-free return series (or a constant) over the
    same window; its arithmetic mean x252 is the annual rate used for Sharpe
    ratios, so only information available in the window is used.
    """
    mu, cov = annualised_moments(returns)
    rf = float(np.mean(rf_daily)) * TRADING_DAYS
    if len(assets) != len(mu):
        raise ValueError("Asset labels do not match the return matrix.")
    if weights is None:
        weights = solve_portfolios(mu, cov, rf, portfolios)
    return AnalysisState(tuple(assets), mu, cov, rf, dict(weights))
