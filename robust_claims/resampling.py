"""Resampling schemes that generate plausible alternative return histories.

Each scheme returns a list of return matrices with the same shape as the
estimation window. ``stationary`` (Politis and Romano, 1994) preserves serial
dependence such as volatility clustering through random-length blocks with
geometric lengths of mean ``block_mean``; ``iid`` draws single days with
replacement (Efron, 1979); ``gaussian`` draws from a multivariate normal with
the window's mean and covariance (a parametric bootstrap); ``halves`` splits the
window into its two chronological halves, a deterministic two-sample
consistency check. Risk-free returns are resampled with the same indices so a
resampled window keeps its own rate.
"""

from __future__ import annotations

import numpy as np

SCHEMES = ("stationary", "iid", "gaussian", "halves")


def stationary_indices(n: int, draws: int, block_mean: float, rng: np.random.Generator) -> np.ndarray:
    """Index matrix (draws, n) of the circular stationary bootstrap."""
    if block_mean < 1:
        raise ValueError("block_mean must be at least 1.")
    p = 1.0 / block_mean
    idx = np.empty((draws, n), dtype=np.int64)
    idx[:, 0] = rng.integers(n, size=draws)
    restart = rng.random((draws, n)) < p
    fresh = rng.integers(n, size=(draws, n))
    for t in range(1, n):
        idx[:, t] = np.where(restart[:, t], fresh[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def resample(returns: np.ndarray, rf: np.ndarray, scheme: str, draws: int,
             rng: np.random.Generator, block_mean: float = 21.0) -> list[tuple[np.ndarray, np.ndarray]]:
    """Return ``draws`` resampled (returns, rf) windows (two for ``halves``)."""
    r = np.asarray(returns, dtype=float)
    f = np.asarray(rf, dtype=float)
    n = r.shape[0]
    if scheme == "stationary":
        idx = stationary_indices(n, draws, block_mean, rng)
        return [(r[i], f[i]) for i in idx]
    if scheme == "iid":
        idx = rng.integers(n, size=(draws, n))
        return [(r[i], f[i]) for i in idx]
    if scheme == "gaussian":
        mean = r.mean(axis=0)
        chol = np.linalg.cholesky(np.cov(r, rowvar=False, ddof=1) + 1e-14 * np.eye(r.shape[1]))
        out = []
        for _ in range(draws):
            z = rng.standard_normal(r.shape)
            out.append((mean + z @ chol.T, f))
        return out
    if scheme == "halves":
        h = n // 2
        return [(r[:h], f[:h]), (r[h:], f[h:])]
    raise ValueError(f"Unknown scheme {scheme!r}; choose one of {SCHEMES}.")
