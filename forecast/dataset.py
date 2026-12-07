"""Point-in-time features and 21-day forward-return labels.

Positions refer to rows of the price frame. A row at position ``i`` describes
the close of that day:

- every feature uses prices at positions ``<= i`` only;
- the label is the simple return from ``P[i]`` to ``P[i + HORIZON]``, so it is
  known only at position ``i + HORIZON``.

This matches the walk-forward harness: a rebalance at returns index ``t``
estimates from prices up to position ``t`` and holds from ``P[t]`` to
``P[t + 21]``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import TRADING_DAYS

HORIZON = 21                     # trading days, one harness holding period
HIST_WINDOW = 504                # the harness's primary estimation window
HIST_MIN_PERIODS = 252
PERIODS_PER_YEAR = TRADING_DAYS / HORIZON   # = 12

FEATURES = (
    "ret_1m", "ret_3m", "ret_6m", "ret_12m",
    "ma_gap_50", "ma_gap_200", "vol_3m", "drawdown_12m",
)
LABEL = "target"
# Cross-sectional versions: each feature ranked across stocks on its date and
# scaled to [-0.5, 0.5]. They carry only "which stock is higher", so a level
# shift (for example a bear year in training) cannot leak into them.
XS_FEATURES = tuple(f"xs_{name}" for name in FEATURES + ("hist_mean",))
XS_LABEL = "target_xs"           # label minus that date's average label


def build_frame(prices: pd.DataFrame) -> pd.DataFrame:
    """Return one row per (date, ticker) with features, baseline mean and label.

    ``hist_mean`` is the current method at the forecast horizon: the trailing
    504-day arithmetic mean daily return times 21 (at least 252 days once the
    sample is shorter). Rows keep NaN where history or the label is missing.
    """
    daily = prices.pct_change()
    wide = {
        "ret_1m": prices.pct_change(21),
        "ret_3m": prices.pct_change(63),
        "ret_6m": prices.pct_change(126),
        "ret_12m": prices.pct_change(252),
        "ma_gap_50": prices / prices.rolling(50).mean() - 1,
        "ma_gap_200": prices / prices.rolling(200).mean() - 1,
        "vol_3m": daily.rolling(63).std() * np.sqrt(TRADING_DAYS),
        "drawdown_12m": prices / prices.rolling(252).max() - 1,
        "hist_mean": daily.rolling(HIST_WINDOW, min_periods=HIST_MIN_PERIODS).mean() * HORIZON,
        LABEL: prices.shift(-HORIZON) / prices - 1,
    }
    pos = pd.DataFrame(np.repeat(np.arange(len(prices))[:, None], prices.shape[1], axis=1),
                       index=prices.index, columns=prices.columns)
    wide["pos"] = pos
    frame = pd.concat({name: df.stack(future_stack=True) for name, df in wide.items()}, axis=1)
    frame.index.names = ["date", "ticker"]
    frame["pos"] = frame["pos"].astype(int)
    by_date = frame.groupby(level="date")
    for name in FEATURES + ("hist_mean",):
        rank = by_date[name].rank()
        count = by_date[name].transform("count")
        frame[f"xs_{name}"] = (rank - 1) / (count - 1) - 0.5
    frame[XS_LABEL] = frame[LABEL] - by_date[LABEL].transform("mean")
    frame["hist_grand"] = by_date["hist_mean"].transform("mean")
    return frame


def training_rows(frame: pd.DataFrame, origin: int, horizon: int = HORIZON) -> pd.DataFrame:
    """Rows usable for a model fitted at ``origin``: complete and label matured.

    A label at position ``i`` is realised at ``i + horizon``; rows whose label
    would cross the origin are dropped (purged), not merely the origin itself.
    """
    matured = frame["pos"] + horizon <= origin
    complete = frame[list(FEATURES) + ["hist_mean", LABEL]].notna().all(axis=1)
    return frame[matured & complete]


def rows_at(frame: pd.DataFrame, origin: int) -> pd.DataFrame:
    """Feature rows for the forecast made at ``origin`` (label may be unknown)."""
    rows = frame[frame["pos"] == origin]
    if rows[list(FEATURES) + ["hist_mean"]].isna().any().any():
        raise ValueError(f"Features are incomplete at position {origin}.")
    return rows


def annualise(horizon_return: np.ndarray | pd.Series | float):
    """Convert a 21-day simple-return forecast to the optimizer's annual input.

    Uses the repository's arithmetic convention: daily-equivalent ``r / 21``,
    then x252, which is x12. Forecast noise is scaled by 12 too. This is not a
    compounded (CAGR) conversion.
    """
    return horizon_return * PERIODS_PER_YEAR
