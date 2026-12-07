"""Pooled Ridge and gradient-boosted-tree forecasts, refitted at each origin.

One model is shared by all ten stocks (rows are stock x day). Training uses
only rows whose 21-day label matured by the origin. Ridge's penalty and each
blend weight are chosen on an inner validation block (the last
``VALIDATION_DAYS`` matured origins), whose inner training rows are purged so
that no inner-training label overlaps the validation block. The trees use fixed,
conservative settings and are not tuned.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from forecast.baselines import BASELINES
from forecast.blend import blend, choose_blend
from forecast.dataset import FEATURES, HORIZON, LABEL, XS_FEATURES, XS_LABEL, rows_at, training_rows
from forecast.shrinkage import bayes_stein

VALIDATION_DAYS = 126
RIDGE_ALPHAS = (1.0, 10.0, 100.0, 1000.0)
# Round 2 (after the overfitting diagnosis): a wider grid reaching near-zero signal.
XS_ALPHAS = (1.0, 10.0, 100.0, 1000.0, 1e4, 1e5)


def make_ridge(alpha: float):
    # The scaler sits inside the pipeline, so it is fitted on training rows only.
    return make_pipeline(StandardScaler(), Ridge(alpha=alpha))


def make_gbt():
    return HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=200,
                                         min_samples_leaf=50, random_state=0)


def _fit_predict(model, train: pd.DataFrame, rows: pd.DataFrame,
                 x: tuple[str, ...] = FEATURES, y: str = LABEL) -> np.ndarray:
    model.fit(train[list(x)].to_numpy(), train[y].to_numpy())
    return model.predict(rows[list(x)].to_numpy())


def _train_r2(model, train: pd.DataFrame) -> float:
    """In-sample R2 of an already fitted model (vs the training mean)."""
    y = train[LABEL].to_numpy()
    resid = y - model.predict(train[list(FEATURES)].to_numpy())
    return float(1 - resid @ resid / ((y - y.mean()) @ (y - y.mean())))


def xs_ridge(train: pd.DataFrame, rows: pd.DataFrame, inner: pd.DataFrame,
             validation: pd.DataFrame) -> tuple[np.ndarray, float]:
    """Cross-sectional Ridge: ranked features -> return relative to that date's average.

    Removing the market-wide part of each label (about a quarter of the
    variance here) leaves only what distinguishes one stock from another. The
    level added back is the date's average historical mean, so the forecast is
    ``hist_grand + predicted relative return``.
    """
    def errors(alpha: float) -> float:
        pred = _fit_predict(Ridge(alpha=alpha), inner, validation, XS_FEATURES, XS_LABEL)
        return float(np.mean((pred - validation[XS_LABEL].to_numpy()) ** 2))

    alpha = min(XS_ALPHAS, key=errors)
    relative = _fit_predict(Ridge(alpha=alpha), train, rows, XS_FEATURES, XS_LABEL)
    return rows["hist_grand"].to_numpy() + relative, alpha


def inner_split(train: pd.DataFrame, origin: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validation = the last VALIDATION_DAYS matured origins; inner train is purged."""
    last = origin - HORIZON
    validation = train[train["pos"] > last - VALIDATION_DAYS]
    val_start = int(validation["pos"].min())
    inner = train[train["pos"] + HORIZON <= val_start]
    return inner, validation


def forecast_at(frame: pd.DataFrame, origin: int, window: np.ndarray | None = None
                ) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    """All 21-day forecasts for the stocks at ``origin`` plus tuning diagnostics.

    ``window`` is the harness's estimation window of daily returns ending at
    ``origin`` (same rows as ``hist_mean``); Bayes-Stein and the combination
    are produced only when it is given.
    """
    train = training_rows(frame, origin)
    rows = rows_at(frame, origin)
    preds = {name: fn(train, rows) for name, fn in BASELINES.items()}

    inner, validation = inner_split(train, origin)
    val_actual = validation[LABEL].to_numpy()
    val_hist = validation["hist_mean"].to_numpy()

    ridge_val = {a: _fit_predict(make_ridge(a), inner, validation) for a in RIDGE_ALPHAS}
    alpha = min(RIDGE_ALPHAS, key=lambda a: float(np.mean((ridge_val[a] - val_actual) ** 2)))
    gbt_val = _fit_predict(make_gbt(), inner, validation)

    ridge, gbt = make_ridge(alpha), make_gbt()
    preds["ridge"] = _fit_predict(ridge, train, rows)
    preds["gbt"] = _fit_predict(gbt, train, rows)
    a_ridge = choose_blend(ridge_val[alpha], val_hist, val_actual)
    a_gbt = choose_blend(gbt_val, val_hist, val_actual)
    preds["blend_ridge"] = blend(a_ridge, preds["ridge"], preds["hist_mean"])
    preds["blend_gbt"] = blend(a_gbt, preds["gbt"], preds["hist_mean"])
    preds["xs_ridge"], xs_alpha = xs_ridge(train, rows, inner, validation)

    info = {"ridge_alpha": alpha, "blend_a_ridge": a_ridge, "blend_a_gbt": a_gbt,
            "xs_ridge_alpha": xs_alpha, "ridge_train_r2": _train_r2(ridge, train),
            "gbt_train_r2": _train_r2(gbt, train),
            "train_rows": len(train), "inner_rows": len(inner), "validation_rows": len(validation)}
    if window is not None:
        bs_daily, w = bayes_stein(window)
        preds["bayes_stein"] = bs_daily * HORIZON
        preds["combo"] = (preds["bayes_stein"] + preds["xs_ridge"]) / 2
        info["bayes_stein_w"] = w
    return preds, info
