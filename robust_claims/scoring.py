"""Resampling support of explanation claims.

For an estimation window X with analysis state A(X) and a claim phi that is true
in A(X), the resampling support is

    rho(phi) = (1 / |D|) * sum_{b in D} 1[ phi(A(X*_b)) ],

where X*_b are resampled windows and D the draws in which phi is defined (all
portfolios it mentions were solved). With ``reoptimise=True`` (the proposed
pipeline bootstrap) every draw re-runs the unchanged baseline optimiser, so the
score reflects estimation error in the weights as well as in the moments. With
``reoptimise=False`` the original weights are kept and only the moments are
re-estimated (an ablation).

``support_matrix`` returns the full draws x claims truth matrix (int8: 1 true,
0 false, -1 undefined) so that smaller numbers of draws can be studied by
taking leading rows.
"""

from __future__ import annotations

import numpy as np

from robust_claims.analysis import AnalysisState, analyse
from robust_claims.claims import Claim, holds
from robust_claims.resampling import resample

UNDEFINED = -1


def truth_vector(claims: list[Claim], state: AnalysisState) -> np.ndarray:
    out = np.empty(len(claims), dtype=np.int8)
    for n, claim in enumerate(claims):
        value = holds(claim, state)
        out[n] = UNDEFINED if value is None else int(value)
    return out


def support_matrix(claims: list[Claim], returns: np.ndarray, rf: np.ndarray, base: AnalysisState,
                   scheme: str, draws: int, rng: np.random.Generator, *,
                   block_mean: float = 21.0, reoptimise: bool = True) -> np.ndarray:
    """Truth of each claim in each resampled analysis, shape (draws, claims)."""
    rows = []
    for r_star, f_star in resample(returns, rf, scheme, draws, rng, block_mean=block_mean):
        weights = None if reoptimise else base.weights
        state = analyse(r_star, f_star, base.assets, weights=weights)
        rows.append(truth_vector(claims, state))
    return np.vstack(rows) if rows else np.empty((0, len(claims)), dtype=np.int8)


def support(matrix: np.ndarray, draws: int | None = None) -> np.ndarray:
    """Share of defined draws (leading ``draws`` rows) in which each claim holds.

    A claim undefined in every draw gets support 0: the analysis could not
    reproduce it at all.
    """
    m = matrix if draws is None else matrix[:draws]
    defined = m != UNDEFINED
    hits = (m == 1).sum(axis=0)
    counts = defined.sum(axis=0)
    return np.where(counts > 0, hits / np.maximum(counts, 1), 0.0)
