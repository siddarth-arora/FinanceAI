"""Offline tests for the covariance study helpers (paper/experiments).

Synthetic data only; the frozen Parquet is never read.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

EXPERIMENTS = Path(__file__).resolve().parents[1] / "paper" / "experiments"
if str(EXPERIMENTS) not in sys.path:
    sys.path.insert(0, str(EXPERIMENTS))

import common  # noqa: E402
import covariance_study as cs  # noqa: E402


@pytest.fixture
def returns():
    rng = np.random.default_rng(0)
    loadings = rng.standard_normal((10, 10))
    factors = rng.standard_t(df=5, size=(700, 10))
    return 0.01 * factors @ loadings / np.sqrt(10)


def _lw_cc_bruteforce(r):
    """Literal loop version of the Ledoit-Wolf (2003) constant-correlation formulas."""
    n, p = r.shape
    x = r - r.mean(axis=0)
    s = x.T @ x / n
    sd = np.sqrt(np.diag(s))
    r_bar = sum(s[i, j] / (sd[i] * sd[j]) for i in range(p) for j in range(p) if i != j) / (p * (p - 1))
    f = np.array([[s[i, i] if i == j else r_bar * sd[i] * sd[j] for j in range(p)] for i in range(p)])
    pi = np.zeros((p, p))
    for i in range(p):
        for j in range(p):
            pi[i, j] = np.mean((x[:, i] * x[:, j] - s[i, j]) ** 2)
    rho = np.trace(pi)
    for i in range(p):
        for j in range(p):
            if i == j:
                continue
            th_ii = np.mean((x[:, i] ** 2 - s[i, i]) * (x[:, i] * x[:, j] - s[i, j]))
            th_jj = np.mean((x[:, j] ** 2 - s[j, j]) * (x[:, i] * x[:, j] - s[i, j]))
            rho += r_bar / 2 * (sd[j] / sd[i] * th_ii + sd[i] / sd[j] * th_jj)
    gamma = np.sum((f - s) ** 2)
    delta = min(max((pi.sum() - rho) / gamma / n, 0.0), 1.0)
    return (delta * f + (1 - delta) * s) * n / (n - 1), delta


def test_every_estimator_is_symmetric_finite_psd(returns):
    est = cs.base_estimates(returns, 600, 504)
    covs = dict(est["covs"])
    ew, lw = covs["ewma_0.97"], covs["lw_cc"]
    for a in cs.ALPHAS:
        covs[f"blend_{a}"] = cs.blend_cov(ew, lw, a)
    covs["average"] = (covs["sample"] + covs["lw_identity"] + lw + ew) / 4
    assert set(covs) >= {"sample", "lw_identity", "lw_cc"} | {f"ewma_{l:.2f}" for l in cs.LAMBDAS}
    for name, c in covs.items():
        assert np.isfinite(c).all(), name
        assert np.allclose(c, c.T, rtol=0, atol=1e-15), name
        assert np.linalg.eigvalsh((c + c.T) / 2).min() > 0, name
        common.assert_valid_cov(c, name)


def test_assert_valid_cov_rejects_rather_than_repairs():
    good = np.array([[1.0, 0.2], [0.2, 1.0]])
    with pytest.raises(AssertionError):
        common.assert_valid_cov(np.array([[1.0, 0.3], [0.2, 1.0]]))
    with pytest.raises(AssertionError):
        common.assert_valid_cov(np.array([[1.0, 2.0], [2.0, 1.0]]))
    with pytest.raises(AssertionError):
        common.assert_valid_cov(np.array([[np.nan, 0.0], [0.0, 1.0]]))
    assert common.assert_valid_cov(good) is not None


def test_lw_cc_matches_bruteforce_and_intensity_in_unit_interval(returns):
    for n in (30, 252, 504):
        cov, delta = common.ledoit_wolf_cc_cov(returns[:n])
        ref_cov, ref_delta = _lw_cc_bruteforce(returns[:n])
        assert 0.0 <= delta <= 1.0
        assert delta == pytest.approx(ref_delta, rel=1e-10, abs=1e-12)
        assert np.allclose(cov, ref_cov, rtol=1e-10, atol=1e-16)


def test_lw_cc_intensity_clipped_for_short_noisy_sample():
    rng = np.random.default_rng(3)
    _, delta = common.ledoit_wolf_cc_cov(rng.standard_normal((12, 10)))
    assert 0.0 <= delta <= 1.0


@pytest.mark.parametrize("lam", cs.LAMBDAS)
def test_ewma_weights_sum_to_one_and_match_ewma_cov(returns, lam):
    w = common.ewma_weights(504, lam)
    assert w.sum() == pytest.approx(1.0, abs=1e-12)
    assert np.all(np.diff(w) > 0)  # newest observation weighs most
    win = returns[:504]
    x = win - w @ win
    assert np.allclose(common.ewma_cov(win, lam), (x * w[:, None]).T @ x, rtol=1e-12, atol=0)


def test_qlike_zero_iff_prediction_equals_realised():
    r2 = np.array([1e-4, 3e-4, 2.5e-5])
    assert np.allclose(common.qlike(r2, r2), 0.0, atol=1e-15)
    assert np.all(common.qlike(r2, r2 * 1.5) > 0)
    assert np.all(common.qlike(r2, r2 / 1.5) > 0)


def test_estimates_at_t_ignore_returns_after_t(returns):
    t = 600
    before = cs.base_estimates(returns, t, 504)
    altered = returns.copy()
    altered[t:] = np.random.default_rng(99).standard_normal(altered[t:].shape) * 0.05
    after = cs.base_estimates(altered, t, 504)
    for name in before["covs"]:
        assert np.array_equal(before["covs"][name], after["covs"][name]), name
    assert before["lw_cc_delta"] == after["lw_cc_delta"]
    assert np.array_equal(before["mu"], after["mu"])
    assert np.array_equal(cs.gmv_weights(before["covs"]["sample"]),
                          cs.gmv_weights(after["covs"]["sample"]))


def test_choose_alpha_uses_only_completed_holds():
    hold = cs.HOLD
    t = 10 * hold
    good = np.ones(len(cs.ALPHAS))
    good[2] = 0.0  # past evidence favours alpha = 0.2
    history = {s: good for s in range(0, t, hold)}
    # A hold that has not finished by t (or lies after t) must not be used.
    future = np.ones(len(cs.ALPHAS)); future[9] = -100.0
    history[t - hold + 1] = future
    history[t] = future
    history[t + hold] = future
    alpha, used = cs.choose_alpha(history, t, k=12)
    assert alpha == 0.2 and used == 10
    alpha6, used6 = cs.choose_alpha(history, t, k=6)
    assert alpha6 == 0.2 and used6 == 6


def test_choose_alpha_default_without_history_and_tie_break():
    assert cs.choose_alpha({}, 500, 12) == (cs.DEFAULT_ALPHA, 0)
    flat = {0: np.zeros(len(cs.ALPHAS))}
    assert cs.choose_alpha(flat, cs.HOLD, 6) == (0.0, 1)


def test_window_floor_for_warmup():
    assert cs.window_length(600, 504) == 504
    assert cs.window_length(300, 504) == 300
    with pytest.raises(AssertionError):
        cs.window_length(200, 504)


def test_lw_variance_test_identical_series_and_clear_difference():
    rng = np.random.default_rng(5)
    a = rng.standard_normal(500) * 0.01
    idx = common.stationary_bootstrap_indices(500, 500, 21, np.random.default_rng(7))
    same = common.lw_variance_test(a, a.copy(), idx)
    assert same["vol_ratio"] == pytest.approx(1.0)
    diff = common.lw_variance_test(a, 2 * rng.standard_normal(500) * 0.01, idx)
    assert diff["vol_ratio"] < 1 and diff["p_value"] < 0.01
