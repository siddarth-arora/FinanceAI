"""Scoring rules, recalibration and inference for claim-validity forecasts.

A score s in [0, 1] attached to a claim is read as a forecast of the
probability that the claim is valid out of sample (y in {0, 1}). We report

* Brier score  mean (s - y)^2 (Brier, 1950) and its decomposition-free skill
  relative to a reference forecast;
* log loss with scores clipped to [eps, 1 - eps];
* expected calibration error with equal-width bins (Naeini et al., 2015);
* AUROC, the probability that a valid claim outscores an invalid one;
* selective precision and coverage at a threshold tau (Geifman and El-Yaniv,
  2017): coverage is the share of claims stated, precision the share of stated
  claims that are valid.

Isotonic recalibration uses the pool-adjacent-violators algorithm fitted on a
chronologically earlier calibration period only. Uncertainty is quantified by
resampling whole rebalance dates (claims made on the same date are dependent),
and loss differences are tested with a Diebold-Mariano statistic on the
per-date loss series using a Newey-West variance.
"""

from __future__ import annotations

import numpy as np

EPS = 1e-4


def brier(s: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((np.asarray(s, float) - np.asarray(y, float)) ** 2))


def log_loss(s: np.ndarray, y: np.ndarray) -> float:
    s = np.clip(np.asarray(s, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(s) + (1 - y) * np.log(1 - s)))


def ece(s: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    s = np.asarray(s, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    which = np.clip(np.digitize(s, edges[1:-1], right=True), 0, bins - 1)
    total = 0.0
    for b in range(bins):
        mask = which == b
        if mask.any():
            total += mask.mean() * abs(s[mask].mean() - y[mask].mean())
    return float(total)


def reliability(s: np.ndarray, y: np.ndarray, bins: int = 10) -> list[dict]:
    s = np.asarray(s, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    which = np.clip(np.digitize(s, edges[1:-1], right=True), 0, bins - 1)
    rows = []
    for b in range(bins):
        mask = which == b
        if mask.any():
            rows.append({"lo": float(edges[b]), "hi": float(edges[b + 1]), "n": int(mask.sum()),
                         "mean_score": float(s[mask].mean()), "valid_rate": float(y[mask].mean())})
    return rows


def auroc(s: np.ndarray, y: np.ndarray) -> float:
    """Mann-Whitney estimate with average ranks for ties; NaN if one class is absent."""
    s = np.asarray(s, float)
    y = np.asarray(y, int)
    pos, neg = int(y.sum()), int(len(y) - y.sum())
    if pos == 0 or neg == 0:
        return float("nan")
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(len(s), float)
    sorted_s = s[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and sorted_s[j + 1] == sorted_s[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return float((ranks[y == 1].sum() - pos * (pos + 1) / 2) / (pos * neg))


def selective(s: np.ndarray, y: np.ndarray, tau: float) -> dict:
    s = np.asarray(s, float)
    y = np.asarray(y, float)
    stated = s >= tau
    return {"tau": tau, "coverage": float(stated.mean()),
            "precision": float(y[stated].mean()) if stated.any() else float("nan"),
            "withheld_valid_rate": float(y[~stated].mean()) if (~stated).any() else float("nan")}


def risk_coverage(s: np.ndarray, y: np.ndarray, points: int = 101) -> tuple[np.ndarray, np.ndarray, float]:
    """Error rate of the top-scored fraction c of claims, for c in (0, 1]; and its area."""
    s = np.asarray(s, float)
    y = np.asarray(y, float)
    order = np.argsort(-s, kind="mergesort")
    errors = np.cumsum(1 - y[order]) / np.arange(1, len(y) + 1)
    cov = np.linspace(1.0 / len(y), 1.0, points)
    k = np.clip(np.ceil(cov * len(y)).astype(int) - 1, 0, len(y) - 1)
    risk = errors[k]
    return cov, risk, float(np.mean(errors))


class Isotonic:
    """Non-decreasing least-squares fit of y on s (pool adjacent violators)."""

    def fit(self, s: np.ndarray, y: np.ndarray) -> "Isotonic":
        s = np.asarray(s, float)
        y = np.asarray(y, float)
        order = np.argsort(s, kind="mergesort")
        xs, ys = s[order], y[order]
        # Collapse ties first so the fit is a function of s.
        ux, start = np.unique(xs, return_index=True)
        sums = np.add.reduceat(ys, start)
        counts = np.diff(np.append(start, len(xs))).astype(float)
        values, weights, lefts = [], [], []
        for x, total, c in zip(ux, sums, counts):
            values.append(total / c)
            weights.append(c)
            lefts.append(x)
            while len(values) > 1 and values[-2] > values[-1]:
                w = weights[-2] + weights[-1]
                v = (values[-2] * weights[-2] + values[-1] * weights[-1]) / w
                values[-2:] = [v]
                weights[-2:] = [w]
                lefts.pop()
        self.x_ = np.asarray(lefts)
        self.y_ = np.asarray(values)
        return self

    def predict(self, s: np.ndarray) -> np.ndarray:
        """Step function: the fitted value of the block whose left edge is at or below s."""
        s = np.asarray(s, float)
        k = np.searchsorted(self.x_, s, side="right") - 1
        return self.y_[np.clip(k, 0, len(self.y_) - 1)]


def date_bootstrap(groups: np.ndarray, stat, reps: int = 2000, seed: int = 0, block: int = 1) -> tuple[float, float]:
    """Percentile 95% interval of ``stat(index_array)`` resampling whole groups (dates).

    Groups are taken in sorted (chronological) order. With ``block > 1`` the
    resample is a circular moving-block bootstrap of consecutive dates, which
    keeps the dependence between dates whose outcome windows overlap; ``block=1``
    resamples single dates independently.
    """
    if block < 1:
        raise ValueError("block must be at least 1.")
    rng = np.random.default_rng(seed)
    uniq, inverse = np.unique(groups, return_inverse=True)
    members = [np.flatnonzero(inverse == g) for g in range(len(uniq))]
    n = len(uniq)
    n_blocks = -(-n // block)
    values = []
    for _ in range(reps):
        starts = rng.integers(n, size=n_blocks)
        pick = ((starts[:, None] + np.arange(block)[None, :]) % n).ravel()[:n]
        idx = np.concatenate([members[g] for g in pick])
        values.append(stat(idx))
    lo, hi = np.percentile(values, [2.5, 97.5])
    return float(lo), float(hi)


def diebold_mariano(loss_a: np.ndarray, loss_b: np.ndarray, lag: int) -> dict:
    """DM test of equal mean loss on a per-date series; HAC (Bartlett) variance, N(0,1) p-value."""
    from scipy.stats import norm

    d = np.asarray(loss_a, float) - np.asarray(loss_b, float)
    n = len(d)
    dc = d - d.mean()
    lrv = float(dc @ dc / n)
    for k in range(1, lag + 1):
        lrv += 2 * (1 - k / (lag + 1)) * float(dc[k:] @ dc[:-k] / n)
    stat = d.mean() / np.sqrt(lrv / n) if lrv > 0 else 0.0
    return {"mean_diff": float(d.mean()), "stat": float(stat), "p_value": float(2 * (1 - norm.cdf(abs(stat)))),
            "n_dates": n, "lag": lag}
