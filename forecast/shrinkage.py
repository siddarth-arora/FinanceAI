"""Bayes-Stein shrinkage of the historical mean (Jorion, 1986).

Pulls each stock's sample mean towards the mean of the minimum-variance
portfolio. The intensity ``w`` is closed-form: it grows when the means are
noisy relative to how far apart they are, so nothing is tuned on outcomes.
"""

from __future__ import annotations

import numpy as np


def bayes_stein(window: np.ndarray) -> tuple[np.ndarray, float]:
    """Shrunk mean daily returns and the intensity ``w`` for a T x N window.

    ``w = (N + 2) / ((N + 2) + T (mu - mu0)' S^-1 (mu - mu0))``, with
    ``S = (T - 1) / (T - N - 2)`` x sample covariance and ``mu0`` the
    (unconstrained) minimum-variance portfolio's mean.
    """
    t, n = window.shape
    if t <= n + 2:
        raise ValueError("Bayes-Stein needs more observations than assets + 2.")
    mu = window.mean(axis=0)
    s_inv = np.linalg.inv(np.cov(window, rowvar=False) * (t - 1) / (t - n - 2))
    one = np.ones(n)
    mu0 = float(one @ s_inv @ mu / (one @ s_inv @ one))
    d = mu - mu0
    w = float((n + 2) / ((n + 2) + t * d @ s_inv @ d))
    return (1 - w) * mu + w * mu0, w
