"""Out-of-sample validity of a claim made at rebalance date t.

Two targets, chosen by the claim's family (``claims.TARGET``):

* ``persistence`` (allocation claims): does the claim still hold in the analysis
  re-estimated H trading days later, on the window that ends the day before
  t + H? This is what an investor who revisits the explanation sees.
* ``realised`` (risk and return claims): does the claim hold for the realised
  moments of the next H trading days [t, t + H) when the portfolios keep the
  weights chosen at t (constant mix, rebalanced daily)? Realised moments use
  the same estimators as the analysis, so the claim language is unchanged.

Neither target uses data before t for the outcome, and the estimation window
used to make the claim ends at t - 1, so there is no look-ahead.
"""

from __future__ import annotations

import numpy as np

from robust_claims.analysis import AnalysisState, analyse
from robust_claims.claims import Claim, holds


def realised_state(base: AnalysisState, forward_returns: np.ndarray, forward_rf: np.ndarray) -> AnalysisState:
    """Realised moments of the forward window with the weights chosen at t."""
    return analyse(forward_returns, forward_rf, base.assets, weights=base.weights)


def outcome(claim: Claim, realised: AnalysisState, later: AnalysisState | None) -> int:
    """1 valid, 0 invalid, -1 undefined (e.g. a later solve failed)."""
    state = later if claim.target == "persistence" else realised
    if state is None:
        return -1
    value = holds(claim, state)
    return -1 if value is None else int(value)
