"""Offline tests for the resampling-qualified claim study (synthetic data only)."""

import numpy as np
import pandas as pd
import pytest

from robust_claims.analysis import AnalysisState, analyse, annualised_moments
from robust_claims.calibration import (Isotonic, auroc, brier, date_bootstrap, diebold_mariano, ece,
                                       log_loss, risk_coverage, selective)
from robust_claims.claims import FAMILY, Claim, catalogue, counterfactuals, holds
from robust_claims.data import ReturnPanel, parse_french_csv, parse_french_factors
from robust_claims.outcomes import outcome, realised_state
from robust_claims.resampling import resample, stationary_indices
from robust_claims.scoring import UNDEFINED, support, support_matrix
from robust_claims.verifier import MALFORMED, QUALIFIED, REJECTED, STATED, parse_claim, verify

ASSETS = ("A", "B", "C", "D")


@pytest.fixture
def window():
    rng = np.random.default_rng(7)
    vols = np.array([0.006, 0.010, 0.014, 0.020])
    means = np.array([0.0002, 0.0004, 0.0006, 0.0009])
    corr = np.full((4, 4), 0.3) + 0.7 * np.eye(4)
    cov = corr * np.outer(vols, vols)
    r = rng.multivariate_normal(means, cov, size=400)
    return r, np.full(400, 0.04 / 252)


@pytest.fixture
def state(window):
    r, f = window
    return analyse(r, f, ASSETS)


def test_moments_match_baseline_estimators(window):
    from src.returns import calculate_covariance_matrices, calculate_expected_returns

    r, _ = window
    frame = pd.DataFrame(r, columns=ASSETS)
    mu, cov = annualised_moments(r)
    _, mu_ref = calculate_expected_returns(frame)
    _, cov_ref = calculate_covariance_matrices(frame)
    np.testing.assert_allclose(mu, mu_ref.to_numpy(), rtol=0, atol=1e-15)
    np.testing.assert_allclose(cov, cov_ref.to_numpy(), rtol=1e-12, atol=1e-16)


def test_portfolios_are_valid_and_gmv_has_lowest_volatility(state):
    for p, w in state.weights.items():
        assert w is not None and abs(w.sum() - 1) < 1e-8 and (w >= -1e-8).all()
    assert state.port_vol("GMV") <= state.port_vol("EW") + 1e-12
    assert state.port_sharpe("MS") >= state.port_sharpe("EW") - 1e-9
    np.testing.assert_allclose(state.risk_contributions("MS").sum(), 1.0)


def test_catalogue_claims_are_all_true_and_complete(state):
    claims = catalogue(state)
    assert all(holds(c, state) for c in claims)
    n = len(ASSETS)
    pairs = n * (n - 1) // 2
    # 2 optimised portfolios x (largest + n holds/excludes + concentration) + 3 pairs x 3
    # comparisons + 3 risk contributors + 3 rf claims + 2 asset pair families (+ GMV floor).
    expected = 2 * (1 + n + 1) + 3 * 3 + 3 + 3 + 2 * pairs
    assert len(claims) in (expected, expected + 1)
    assert len(set(claims)) == len(claims)


def test_counterfactuals_are_false(state):
    for claim in catalogue(state):
        for alt in counterfactuals(claim, state.assets):
            assert holds(alt, state) is False


def test_claim_key_round_trip_and_family():
    c = Claim("largest_holding", ("GMV", "A"))
    assert Claim.from_key(c.key) == c
    assert c.family == "allocation" and c.target == "persistence"
    assert Claim("asset_higher_return", ("A", "B")).level == "asset"
    with pytest.raises(ValueError):
        Claim("invented_kind", ())
    assert set(FAMILY.values()) == {"allocation", "risk", "return"}


def test_failed_portfolio_makes_claims_undefined(state):
    broken = AnalysisState(state.assets, state.mu, state.cov, state.rf, dict(state.weights, MS=None))
    assert holds(Claim("largest_holding", ("MS", "A")), broken) is None
    assert holds(Claim("less_volatile", ("GMV", "MS")), broken) is None
    assert all(c.args[0] != "MS" for c in catalogue(broken) if c.level == "portfolio")


def test_stationary_indices_are_valid_and_blocky():
    rng = np.random.default_rng(0)
    idx = stationary_indices(500, 50, 21.0, rng)
    assert idx.shape == (50, 500) and idx.min() >= 0 and idx.max() < 500
    continuation = np.mean((idx[:, 1:] - idx[:, :-1]) % 500 == 1)
    assert 0.9 < continuation < 0.99  # 1 - 1/21 ~ 0.952


def test_resampling_schemes_shapes(window):
    r, f = window
    rng = np.random.default_rng(1)
    for scheme in ("stationary", "iid", "gaussian"):
        draws = resample(r, f, scheme, 3, rng)
        assert len(draws) == 3 and all(d[0].shape == r.shape for d in draws)
    halves = resample(r, f, "halves", 0, rng)
    assert [h[0].shape[0] for h in halves] == [200, 200]
    with pytest.raises(ValueError):
        resample(r, f, "nope", 1, rng)


def test_support_is_reproducible_and_bounded(window, state):
    r, f = window
    claims = catalogue(state)
    m1 = support_matrix(claims, r, f, state, "stationary", 20, np.random.default_rng(3))
    m2 = support_matrix(claims, r, f, state, "stationary", 20, np.random.default_rng(3))
    np.testing.assert_array_equal(m1, m2)
    s = support(m1)
    assert ((s >= 0) & (s <= 1)).all()
    fixed = support(support_matrix(claims, r, f, state, "stationary", 5, np.random.default_rng(3),
                                   reoptimise=False))
    alloc = np.array([c.family == "allocation" for c in claims])
    assert (fixed[alloc] == 1.0).all()  # fixed weights reproduce every allocation claim


def test_support_handles_undefined_draws():
    m = np.array([[1, UNDEFINED], [0, UNDEFINED], [1, UNDEFINED]], dtype=np.int8)
    np.testing.assert_allclose(support(m), [2 / 3, 0.0])
    np.testing.assert_allclose(support(m, 2), [0.5, 0.0])


def test_outcomes_use_the_right_target(window, state):
    r, f = window
    realised = realised_state(state, r[:100], f[:100])
    for p, w in state.weights.items():
        np.testing.assert_array_equal(realised.weights[p], w)
    alloc = Claim("largest_holding", ("GMV", state.assets[int(np.argmax(state.weights["GMV"]))]))
    assert outcome(alloc, realised, state) == 1
    assert outcome(alloc, realised, None) == -1
    risk = Claim("asset_less_volatile", ("A", "D"))
    assert outcome(risk, realised, None) == int(holds(risk, realised))


def test_scoring_rules():
    y = np.array([1, 0, 1, 1, 0])
    assert brier(y.astype(float), y) == 0.0
    assert brier(np.full(5, 0.5), y) == 0.25
    assert log_loss(np.full(5, 0.5), y) == pytest.approx(np.log(2))
    assert auroc(np.array([0.9, 0.1, 0.8, 0.7, 0.2]), y) == 1.0
    assert auroc(np.array([0.5] * 5), y) == 0.5
    assert np.isnan(auroc(np.ones(3), np.ones(3, int)))
    assert ece(np.array([0.8, 0.8, 0.2, 0.2]), np.array([1, 1, 0, 0])) == pytest.approx(0.2)
    sel = selective(np.array([0.95, 0.5, 0.92]), np.array([1, 0, 0]), 0.9)
    assert sel["coverage"] == pytest.approx(2 / 3) and sel["precision"] == 0.5
    cov, risk, area = risk_coverage(np.array([0.9, 0.8, 0.1]), np.array([1, 1, 0]))
    assert risk[0] == 0.0 and risk[-1] == pytest.approx(1 / 3) and 0 <= area <= 1


def test_isotonic_is_monotone_and_fits_means():
    s = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
    y = np.array([0, 1, 0, 1, 1, 1])
    iso = Isotonic().fit(s, y)
    pred = iso.predict(np.linspace(0, 1, 50))
    assert np.all(np.diff(pred) >= -1e-12)
    np.testing.assert_allclose(iso.predict(s), [0, 0.5, 0.5, 1, 1, 1])


def test_date_bootstrap_and_dm():
    groups = np.repeat(np.arange(20), 5)
    values = np.random.default_rng(0).normal(size=100)
    lo, hi = date_bootstrap(groups, lambda i: values[i].mean(), reps=300)
    assert lo < values.mean() < hi
    lo_b, hi_b = date_bootstrap(groups, lambda i: values[i].mean(), reps=300, block=4)
    assert lo_b < values.mean() < hi_b
    # Positively dependent neighbouring dates: blocks widen the interval.
    trend = np.repeat(np.cumsum(np.random.default_rng(2).normal(size=60)), 3)
    g = np.repeat(np.arange(60), 3)
    narrow = np.subtract(*date_bootstrap(g, lambda i: trend[i].mean(), reps=400)[::-1])
    wide = np.subtract(*date_bootstrap(g, lambda i: trend[i].mean(), reps=400, block=10)[::-1])
    assert wide > narrow
    with pytest.raises(ValueError):
        date_bootstrap(groups, lambda i: values[i].mean(), block=0)
    dm = diebold_mariano(np.ones(50), np.ones(50), lag=3)
    assert dm["stat"] == 0.0
    rng = np.random.default_rng(1)
    a = rng.normal(1.0, 0.1, 80)
    assert diebold_mariano(a, a - 0.5 + rng.normal(0, 0.1, 80), lag=2)["p_value"] < 1e-6


def test_verifier_layers(state):
    claims = catalogue(state)
    true_largest = next(c for c in claims if c.kind == "largest_holding" and c.args[0] == "GMV")
    wrong = counterfactuals(true_largest, state.assets)[0]
    raw = [{"kind": true_largest.kind, "args": list(true_largest.args)},
           {"kind": wrong.kind, "args": list(wrong.args)},
           {"kind": "largest_holding", "args": ["GMV", "ZZZ"]},
           {"kind": "asset_less_volatile", "args": ["A", "D"]}]
    supports = {true_largest: 0.97, Claim("asset_less_volatile", ("A", "D")): 0.55}
    result = verify("GMV holds 35.66% in A.", "weights: 35.66%", raw, state, supports.get)
    assert result.numeric_ok
    labels = [v.label for v in result.verdicts]
    assert labels == [STATED, REJECTED, MALFORMED, QUALIFIED]
    assert "55% of resampled histories" in result.verdicts[3].rendered
    bad = verify("It returns 99.9%.", "weights: 35.66%", [], state, supports.get)
    assert not bad.numeric_ok and bad.ungrounded_numbers == ["99.9"]


def test_parse_claim_rejects_bad_roles(state):
    assert parse_claim({"kind": "less_volatile", "args": ["GMV", "A"]}, state) is None
    assert parse_claim({"kind": "asset_less_volatile", "args": ["A", "A"]}, state) is None
    assert parse_claim({"kind": "holds", "args": ["GMV"]}, state) is None
    assert parse_claim({"args": []}, state) is None
    assert parse_claim({"kind": "holds", "args": ["MS", "B"]}, state) == Claim("holds", ("MS", "B"))


FRENCH = """This file was created using the 202610 CRSP database.

  Average Value Weighted Returns -- Daily
,NoDur,Durbl
19260701,   0.02,  -0.28
19260702,   0.29, -99.99

  Average Equal Weighted Returns -- Daily
,NoDur,Durbl
19260701,   9.00,   9.00
"""
FACTORS = """header
,Mkt-RF,SMB,HML,RF
19260701,    0.09,   -0.23,   -0.28,    0.01
19260702,    0.45,   -0.34,   -0.03,    0.02

Copyright
"""


def test_french_parsers():
    frame = parse_french_csv(FRENCH)
    assert list(frame.columns) == ["NoDur", "Durbl"] and len(frame) == 2
    assert frame.iloc[0, 0] == pytest.approx(0.0002) and np.isnan(frame.iloc[1, 1])
    rf = parse_french_factors(FACTORS)
    assert rf.tolist() == pytest.approx([0.0001, 0.0002])


def test_return_panel_validation():
    idx = pd.date_range("2020-01-01", periods=3, name="Date")
    good = ReturnPanel("x", pd.DataFrame({"A": [0.01, 0.0, -0.01]}, index=idx), pd.Series(0.0, index=idx))
    assert good.assets == ("A",)
    with pytest.raises(ValueError):
        ReturnPanel("x", pd.DataFrame({"A": [0.01, np.nan, 0.0]}, index=idx), pd.Series(0.0, index=idx))
    with pytest.raises(ValueError):
        ReturnPanel("x", pd.DataFrame({"A": [0.01, -1.5, 0.0]}, index=idx), pd.Series(0.0, index=idx))
