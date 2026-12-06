"""Opt-in covariance estimators in src/returns.py; the sample default must stay unchanged."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import pipeline
from src.data_loader import load_stock_prices
from src.returns import calculate_covariance_matrices, ledoit_wolf_constant_correlation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paper" / "experiments"))
import common  # noqa: E402  (independent research implementation used as a cross-check)


@pytest.fixture
def returns():
    rng = np.random.default_rng(3)
    # Heterogeneous correlations, so shrinkage towards their average is partial.
    loadings = np.array([0.9, 0.8, 0.6, 0.4, 0.2, 0.1])
    factor = rng.standard_t(5, size=(300, 1))
    data = (factor * loadings + rng.standard_t(5, size=(300, 6)) * np.sqrt(1 - loadings ** 2)) * 0.01
    return pd.DataFrame(data, columns=[f"A{i}" for i in range(6)])


def test_default_is_bit_identical_to_pandas_sample_covariance(returns):
    daily, annual = calculate_covariance_matrices(returns)
    pd.testing.assert_frame_equal(daily, returns.cov(), check_exact=True)
    pd.testing.assert_frame_equal(annual, returns.cov() * 252, check_exact=True)
    explicit = calculate_covariance_matrices(returns, estimator="sample")
    pd.testing.assert_frame_equal(explicit[1], annual, check_exact=True)


def test_ledoit_wolf_cc_matches_research_implementation(returns):
    daily, intensity = ledoit_wolf_constant_correlation(returns)
    reference, reference_intensity = common.ledoit_wolf_cc_cov(returns.to_numpy())
    np.testing.assert_allclose(daily.to_numpy(), reference, rtol=1e-12, atol=0)
    assert intensity == pytest.approx(reference_intensity, abs=1e-12) and 0 < intensity < 1
    assert list(daily.index) == list(returns.columns) == list(daily.columns)
    assert np.allclose(daily, daily.T) and np.linalg.eigvalsh(daily.to_numpy())[0] > 0
    _, annual = calculate_covariance_matrices(returns, estimator="ledoit_wolf_cc")
    np.testing.assert_allclose(annual.to_numpy(), daily.to_numpy() * 252, rtol=1e-15)


def test_shrinkage_keeps_variances_and_moves_correlations_towards_average(returns):
    daily, intensity = ledoit_wolf_constant_correlation(returns)
    sample = returns.cov()
    np.testing.assert_allclose(np.diag(daily), np.diag(sample), rtol=1e-12)
    corr = lambda c: (c / np.sqrt(np.outer(np.diag(c), np.diag(c))))[np.triu_indices(6, 1)]  # noqa: E731
    average = corr(sample.to_numpy()).mean()
    assert np.all(np.abs(corr(daily.to_numpy()) - average) <= np.abs(corr(sample.to_numpy()) - average) + 1e-12)


def test_invalid_inputs_are_rejected(returns):
    with pytest.raises(ValueError, match="Unknown covariance estimator"):
        calculate_covariance_matrices(returns, estimator="ewma")
    constant = returns.copy()
    constant["A0"] = 0.001
    with pytest.raises(ValueError, match="positive return variance"):
        ledoit_wolf_constant_correlation(constant)


def _run(monkeypatch, parquet_path, **kwargs):
    monkeypatch.setattr(pipeline, "load_stock_prices", lambda: load_stock_prices(parquet_path))
    monkeypatch.setattr(pipeline, "RAW_PRICES_PATH", parquet_path)
    monkeypatch.setattr(pipeline, "FRONTIER_POINTS", 8)
    return pipeline.run_mpt_analysis(**kwargs).to_dict()


def test_pipeline_default_payload_unchanged_and_opt_in_recorded(monkeypatch, parquet_path):
    default = _run(monkeypatch, parquet_path)
    explicit = _run(monkeypatch, parquet_path, covariance_estimator="sample")
    assert json.dumps(default, sort_keys=True) == json.dumps(explicit, sort_keys=True)
    assert "covariance_estimator" not in default["metadata"]

    shrunk = _run(monkeypatch, parquet_path, covariance_estimator="ledoit_wolf_cc")
    assert shrunk["metadata"]["covariance_estimator"] == "ledoit_wolf_cc"
    assert 0 <= shrunk["metadata"]["covariance_shrinkage"] <= 1
    assert json.loads(json.dumps(shrunk, allow_nan=False)) == shrunk
    assert shrunk["annual_expected_returns"] == default["annual_expected_returns"]  # mean returns untouched
    for point in shrunk["efficient_frontier"]:
        weights = np.array(list(point["weights"].values()))
        assert weights.sum() == pytest.approx(1.0, abs=1e-8) and weights.min() >= -1e-10
    for ticker, row in shrunk["annual_covariance"].items():
        assert row[ticker] == pytest.approx(default["annual_covariance"][ticker][ticker], rel=1e-12)

    with pytest.raises(ValueError, match="Unknown covariance estimator"):
        _run(monkeypatch, parquet_path, covariance_estimator="bogus")


def test_equicorrelated_data_shrinks_fully_to_target():
    rng = np.random.default_rng(5)
    data = rng.standard_normal((400, 1)) * 0.7 + rng.standard_normal((400, 5)) * 0.3
    _, intensity = ledoit_wolf_constant_correlation(pd.DataFrame(data))
    assert intensity == 1.0  # the constant-correlation target is (nearly) the truth here
