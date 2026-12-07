"""Offline checks for the research forecast package (synthetic prices only)."""

import numpy as np
import pandas as pd
import pytest

from forecast.blend import MIN_FRONTIER_SPAN, blend, choose_blend, frontier_span
from forecast.dataset import (FEATURES, HIST_WINDOW, HORIZON, LABEL, XS_FEATURES, XS_LABEL, annualise,
                              build_frame, rows_at, training_rows)
from forecast.evaluate import hit_rate, ic_permutation_p, rank_ic_by_date
from forecast.shrinkage import bayes_stein
from src.returns import calculate_daily_returns


@pytest.fixture
def long_prices():
    rng = np.random.default_rng(3)
    daily = 0.0004 + 0.015 * rng.standard_normal((700, 3))
    return pd.DataFrame(100 * np.cumprod(1 + daily, axis=0), columns=["AAA", "BBB", "CCC"],
                        index=pd.bdate_range("2020-01-01", periods=700, name="Date"))


def test_features_do_not_look_ahead(long_prices):
    origin = 600
    before = build_frame(long_prices)
    changed = long_prices.copy()
    changed.iloc[origin + 1:] *= 3.0
    after = build_frame(changed)
    cols = list(FEATURES) + ["hist_mean"]
    for frame in (before, after):
        assert frame.index.names == ["date", "ticker"]
    pd.testing.assert_frame_equal(rows_at(before, origin)[cols], rows_at(after, origin)[cols])


def test_label_is_forward_21_day_return(long_prices):
    frame = build_frame(long_prices)
    row = frame.loc[(long_prices.index[400], "BBB")]
    expected = long_prices["BBB"].iloc[400 + HORIZON] / long_prices["BBB"].iloc[400] - 1
    assert row[LABEL] == pytest.approx(expected)
    assert np.isnan(frame.loc[(long_prices.index[-HORIZON], "BBB"), LABEL])


def test_training_rows_purge_labels_crossing_the_origin(long_prices):
    frame = build_frame(long_prices)
    origin = 600
    train = training_rows(frame, origin)
    assert train["pos"].max() == origin - HORIZON
    assert (train["pos"] + HORIZON <= origin).all()
    assert not train[list(FEATURES) + ["hist_mean", LABEL]].isna().any().any()


def test_hist_mean_matches_the_walk_forward_harness(long_prices):
    # Harness: rebalance at returns index t uses r[t - 504:t].mean() * 252.
    frame = build_frame(long_prices)
    r = calculate_daily_returns(long_prices).to_numpy()
    t = 620
    harness_mu = r[t - HIST_WINDOW:t].mean(axis=0) * 252
    ours = annualise(rows_at(frame, t)["hist_mean"].to_numpy())
    np.testing.assert_allclose(ours, harness_mu, rtol=1e-12)


def test_annualise_is_arithmetic_times_twelve():
    assert annualise(0.01) == pytest.approx(0.12)


def test_blend_and_choice_prefer_lower_validation_error():
    hist = np.array([0.01, 0.02, 0.03])
    model = np.array([0.03, 0.02, 0.01])
    np.testing.assert_allclose(blend(0.0, model, hist), hist)
    assert choose_blend(model, hist, actual=model) == 1.0
    assert choose_blend(model, hist, actual=hist) == 0.0


def test_frontier_span_flags_flat_mu():
    gmv = np.array([0.5, 0.5])
    assert frontier_span(np.array([0.10, 0.10]), gmv) < MIN_FRONTIER_SPAN
    assert frontier_span(np.array([0.05, 0.15]), gmv) == pytest.approx(0.05)


def test_rank_ic_skips_flat_dates_and_permutation_p_is_bounded():
    idx = pd.MultiIndex.from_product([pd.date_range("2024-01-01", periods=30), list("ABCDE")],
                                     names=["date", "ticker"])
    actual = pd.Series(np.tile(np.arange(5.0), 30), index=idx)
    np.testing.assert_allclose(rank_ic_by_date(actual, actual), 1.0)
    assert rank_ic_by_date(pd.Series(0.0, index=idx), actual).empty
    assert ic_permutation_p(actual, actual, draws=200) < 0.01
    noise = pd.Series(np.random.default_rng(0).standard_normal(len(idx)), index=idx)
    assert 0.0 < ic_permutation_p(noise, actual, draws=200) <= 1.0


def test_hit_rate_ignores_zero_calls():
    actual = pd.Series([0.1, -0.1, 0.2])
    assert np.isnan(hit_rate(pd.Series([0.0, 0.0, 0.0]), actual))
    assert hit_rate(pd.Series([0.1, 0.0, -0.1]), actual) == 0.5


def test_cross_sectional_columns_are_ranked_and_demeaned(long_prices):
    frame = build_frame(long_prices)
    day = frame.xs(long_prices.index[400], level="date")
    for name in XS_FEATURES:
        assert sorted(day[name]) == [-0.5, 0.0, 0.5]
    assert day[XS_LABEL].sum() == pytest.approx(0.0, abs=1e-12)
    assert (day["hist_grand"] == day["hist_mean"].mean()).all()


def test_bayes_stein_shrinks_towards_one_common_mean():
    rng = np.random.default_rng(5)
    window = 0.0005 + 0.01 * rng.standard_normal((504, 4))
    shrunk, w = bayes_stein(window)
    mu = window.mean(axis=0)
    assert 0 < w < 1
    # Every mean moves the same fraction w towards one common target.
    target = (shrunk - (1 - w) * mu) / w
    np.testing.assert_allclose(target, target[0])
    assert np.ptp(shrunk) == pytest.approx((1 - w) * np.ptp(mu))
    with pytest.raises(ValueError):
        bayes_stein(window[:5])


def test_forecast_at_returns_every_method(long_prices):
    pytest.importorskip("sklearn")
    from forecast.models import forecast_at

    r = calculate_daily_returns(long_prices).to_numpy()
    preds, info = forecast_at(build_frame(long_prices), 650, window=r[650 - HIST_WINDOW:650])
    for name in ("hist_mean", "ridge", "gbt", "blend_ridge", "blend_gbt", "xs_ridge", "bayes_stein", "combo"):
        assert preds[name].shape == (3,) and np.isfinite(preds[name]).all()
    assert info["validation_rows"] > 0 and info["inner_rows"] > 0
    np.testing.assert_allclose(preds["combo"], (preds["bayes_stein"] + preds["xs_ridge"]) / 2)
    assert "bayes_stein" not in forecast_at(build_frame(long_prices), 650)[0]
