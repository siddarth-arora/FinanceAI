"""Prediction metrics for 21-day forecasts against realised 21-day returns."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr


def hit_rate(pred: pd.Series, actual: pd.Series) -> float:
    """Share of non-zero forecasts whose sign matches the outcome."""
    called = pred != 0
    return float((np.sign(pred[called]) == np.sign(actual[called])).mean()) if called.any() else float("nan")


def rank_ic_by_date(pred: pd.Series, actual: pd.Series) -> pd.Series:
    """Spearman correlation across stocks on each origin date.

    Undefined (dropped) on dates where the forecast is flat across stocks.
    """
    out = {}
    for date, p in pred.groupby(level="date"):
        a = actual.loc[p.index]
        if p.nunique() > 1:
            out[date] = spearmanr(p.to_numpy(), a.to_numpy()).statistic
    return pd.Series(out, dtype=float)


def ic_permutation_p(pred: pd.Series, actual: pd.Series, draws: int = 2000, seed: int = 11) -> float:
    """One-sided p-value of the mean rank IC: shuffle forecasts within each date.

    Shuffling values permutes their ranks, so each draw is a Pearson
    correlation of permuted forecast ranks with outcome ranks.
    """
    observed = rank_ic_by_date(pred, actual).mean()
    if np.isnan(observed):
        return float("nan")
    rng = np.random.default_rng(seed)
    null = []
    for date, p in pred.groupby(level="date"):
        if p.nunique() < 2:
            continue
        rp = rankdata(p.to_numpy())
        ra = rankdata(actual.loc[p.index].to_numpy())
        rp, ra = rp - rp.mean(), ra - ra.mean()
        order = np.argsort(rng.random((draws, len(rp))), axis=1)
        null.append(rp[order] @ ra / np.sqrt((rp @ rp) * (ra @ ra)))
    means = np.mean(null, axis=0)
    return float((np.sum(means >= observed - 1e-12) + 1) / (draws + 1))


def prediction_metrics(pred: pd.Series, actual: pd.Series, hist: pd.Series) -> dict[str, float]:
    """Error, out-of-sample R2 (vs historical mean and vs zero), IC and hit rate."""
    err = pred - actual
    sse = float((err ** 2).sum())
    ic = rank_ic_by_date(pred, actual)
    return {
        "rmse": float(np.sqrt((err ** 2).mean())),
        "mae": float(err.abs().mean()),
        "r2_vs_hist_mean": 1 - sse / float(((hist - actual) ** 2).sum()),
        "r2_vs_zero": 1 - sse / float((actual ** 2).sum()),
        "mean_rank_ic": float(ic.mean()) if len(ic) else float("nan"),
        "ic_t_stat": float(ic.mean() / (ic.std(ddof=1) / np.sqrt(len(ic)))) if len(ic) > 1 else float("nan"),
        "ic_positive_share": float((ic > 0).mean()) if len(ic) else float("nan"),
        "hit_rate": hit_rate(pred, actual),
    }


def per_stock(pred: pd.Series, actual: pd.Series) -> pd.DataFrame:
    """Mean forecast vs mean realised return, absolute error and hit rate per ticker."""
    tickers = pred.index.get_level_values("ticker")
    rows = {}
    for t in pd.unique(tickers):
        p, a = pred[tickers == t], actual[tickers == t]
        rows[t] = {"mean_pred": p.mean(), "mean_actual": a.mean(),
                   "mae": (p - a).abs().mean(), "hit_rate": hit_rate(p, a)}
    return pd.DataFrame.from_dict(rows, orient="index")
