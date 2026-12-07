"""Simple 21-day return forecasts that any model must beat.

Each function receives the training rows (labels matured before the origin)
and the rows at the origin, and returns one forecast per ticker at the
21-day horizon.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from forecast.dataset import LABEL


def hist_mean(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """The current method: trailing 504-day mean daily return x 21."""
    return rows["hist_mean"].to_numpy()


def zero(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """No expected excess move. Flat, so usable for error metrics only."""
    return np.zeros(len(rows))


def constant(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """Pooled mean of every matured training label. Flat across stocks."""
    return np.full(len(rows), train[LABEL].mean())


def momentum_12m(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """Assume the next month continues the past year's average monthly pace."""
    return rows["ret_12m"].to_numpy() / 12


def reversal_1m(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """Assume last month's move partly reverses (sign-flipped 1-month return)."""
    return -rows["ret_1m"].to_numpy()


BASELINES = {
    "hist_mean": hist_mean,
    "zero": zero,
    "constant": constant,
    "momentum_12m": momentum_12m,
    "reversal_1m": reversal_1m,
}
