"""Verification of the covariance study: test size, formulas and lookahead.

    python paper/experiments/covariance_verification.py

Writes paper/results/covariance_verification.json. Deterministic (seeded),
offline, NumPy/SciPy only. It checks the study's machinery, not its conclusions:

1. Size of the two significance tests under a true null, on simulated data
   shaped like the study (DM: 24 skewed QLIKE losses; LW variance test: 498
   fat-tailed, volatility-clustered daily returns, 21-day stationary blocks,
   HAC lag 5), plus the power of the variance test at the effect sizes found.
2. Formula cross-checks against independent implementations.
3. Lookahead: estimates and blend weights at t must not change when data at or
   after t (or unfinished holds) are perturbed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common import (diebold_mariano, ewma_cov, ewma_weights, ledoit_wolf_cc_cov, ledoit_wolf_cov,  # noqa: E402
                    lw_variance_test, qlike, sample_cov, stationary_bootstrap_indices)
import covariance_study as cs  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "results" / "covariance_verification.json"
SEED = 11


# --------------------------------------------------------------------------- 1. size and power

def dm_size(reps: int, rng: np.random.Generator, persistence: float) -> dict:
    """Two exchangeable forecasters (equal expected QLIKE) over 24 non-overlapping holds."""
    t = 24
    rejections = {0.05: 0, 0.10: 0}
    for _ in range(reps):
        sigma2 = np.exp(rng.normal(-9.5, 0.5, t))
        realised = sigma2 * rng.chisquare(20, t) / 20  # 21-day ddof=1 variance of a Gaussian hold
        shocks = rng.multivariate_normal([0, 0], [[1, 0.7], [0.7, 1]], t) * 0.3
        u = np.empty_like(shocks)
        u[0] = shocks[0]
        for i in range(1, t):
            u[i] = persistence * u[i - 1] + np.sqrt(1 - persistence ** 2) * shocks[i]
        la, lb = qlike(realised, sigma2 * np.exp(u[:, 0])), qlike(realised, sigma2 * np.exp(u[:, 1]))
        p = diebold_mariano(la, lb)["p_value"]
        for alpha in rejections:
            rejections[alpha] += p < alpha
    return {"reps": reps, "T": t, "forecast_error_persistence": persistence,
            **{f"rejection_rate_{a:.2f}": round(c / reps, 4) for a, c in rejections.items()},
            "mc_se_at_0.05": round(float(np.sqrt(0.05 * 0.95 / reps)), 4)}


def simulate_pair(rng: np.random.Generator, t: int, vol_ratio: float, corr: float) -> tuple[np.ndarray, np.ndarray]:
    """Daily returns of two portfolios: shared stochastic volatility, t(5) innovations."""
    h = np.empty(t)
    h[0] = 0.0
    for i in range(1, t):
        h[i] = 0.97 * h[i - 1] + 0.12 * rng.standard_normal()
    scale = np.exp(h) * 0.007
    z = rng.multivariate_normal([0, 0], [[1, corr], [corr, 1]], t)
    chi = rng.chisquare(5, t)[:, None] / 5
    e = z / np.sqrt(chi) * np.sqrt(3 / 5)  # unit-variance t(5)
    return 0.0004 + scale * e[:, 0] * vol_ratio, 0.0004 + scale * e[:, 1]


def lw_size_power(reps: int, draws: int, rng: np.random.Generator, vol_ratio: float, corr: float) -> dict:
    t = 498
    rejections = 0
    for _ in range(reps):
        a, b = simulate_pair(rng, t, vol_ratio, corr)
        idx = stationary_bootstrap_indices(t, draws, cs.BLOCK_MEAN, rng)
        rejections += lw_variance_test(a, b, idx, lag=5)["p_value"] < 0.05
    return {"reps": reps, "draws": draws, "T": t, "true_vol_ratio": vol_ratio, "correlation": corr,
            "rejection_rate_0.05": round(rejections / reps, 4),
            "mc_se": round(float(np.sqrt(max(rejections / reps, 0.05) * 0.95 / reps)), 4)}


# --------------------------------------------------------------------------- 2. formulas

def lw_cc_reference(r: np.ndarray) -> tuple[np.ndarray, float]:
    """Element-wise loops over Ledoit-Wolf (2003) Appendix B; deliberately unvectorised."""
    n, p = r.shape
    x = r - r.mean(axis=0)
    s = np.zeros((p, p))
    for i in range(p):
        for j in range(p):
            s[i, j] = sum(x[k, i] * x[k, j] for k in range(n)) / n
    sd = [s[i, i] ** 0.5 for i in range(p)]
    r_bar = sum(s[i, j] / (sd[i] * sd[j]) for i in range(p) for j in range(p) if i != j) / (p * (p - 1))
    f = np.array([[s[i, i] if i == j else r_bar * sd[i] * sd[j] for j in range(p)] for i in range(p)])
    pi = np.zeros((p, p))
    for i in range(p):
        for j in range(p):
            pi[i, j] = sum((x[k, i] * x[k, j] - s[i, j]) ** 2 for k in range(n)) / n
    theta_ii = lambda i, j: sum((x[k, i] ** 2 - s[i, i]) * (x[k, i] * x[k, j] - s[i, j]) for k in range(n)) / n  # noqa: E731
    rho = sum(pi[i, i] for i in range(p))
    rho += sum(r_bar / 2 * (sd[j] / sd[i] * theta_ii(i, j) + sd[i] / sd[j] * theta_ii(j, i))
               for i in range(p) for j in range(p) if i != j)
    gamma = sum((f[i, j] - s[i, j]) ** 2 for i in range(p) for j in range(p))
    delta = min(1.0, max(0.0, (sum(pi.ravel()) - rho) / gamma / n))
    return (delta * f + (1 - delta) * s) * n / (n - 1), delta


def lw_identity_reference(r: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit-Wolf (2004) Lemma 3.2-3.5 with explicit Frobenius norms."""
    n, p = r.shape
    x = r - r.mean(axis=0)
    s = x.T @ x / n
    norm2 = lambda a: np.trace(a @ a.T) / p  # noqa: E731
    m = np.trace(s) / p
    d2 = norm2(s - m * np.eye(p))
    b_bar2 = sum(norm2(np.outer(xk, xk) - s) for xk in x) / n ** 2
    delta = min(b_bar2, d2) / d2
    return (delta * m * np.eye(p) + (1 - delta) * s) * n / (n - 1), delta


def formula_checks(rng: np.random.Generator) -> dict:
    r = rng.standard_t(6, size=(80, 5)) * 0.01 @ np.linalg.cholesky(0.5 * np.eye(5) + 0.5).T
    cc, cc_d = ledoit_wolf_cc_cov(r)
    cc_ref, cc_ref_d = lw_cc_reference(r)
    li, li_d = ledoit_wolf_cov(r)
    li_ref, li_ref_d = lw_identity_reference(r)
    w = ewma_weights(len(r), 0.97)
    ewma_ref = sum(w[k] * np.outer(r[k] - w @ r, r[k] - w @ r) for k in range(len(r)))
    import pandas as pd
    losses = rng.lognormal(size=(40,))
    dm0 = diebold_mariano(losses, np.zeros_like(losses), lag=0)["p_value"]
    ttest = stats.ttest_1samp(losses, 0.0).pvalue
    grid = np.linspace(0.5, 2.0, 301)
    draws = rng.chisquare(20, 20000) / 20
    expected_loss = [qlike(draws, h).mean() for h in grid]
    return {
        "lw_cc_max_abs_diff": float(np.abs(cc - cc_ref).max()), "lw_cc_delta_diff": abs(cc_d - cc_ref_d),
        "lw_identity_max_abs_diff": float(np.abs(li - li_ref).max()), "lw_identity_delta_diff": abs(li_d - li_ref_d),
        # Equal up to floating-point summation order, not bit-identical.
        "sample_cov_vs_pandas_max_rel_diff": float(np.abs(sample_cov(r) - pd.DataFrame(r).cov().to_numpy()).max()
                                                   / np.abs(sample_cov(r)).max()),
        "ewma_max_abs_diff": float(np.abs(ewma_cov(r, 0.97) - ewma_ref).max()),
        "ewma_weights_sum": float(w.sum()),
        "dm_lag0_equals_one_sample_t_test": bool(np.isclose(dm0, ttest, rtol=1e-12, atol=0)),
        "qlike_zero_at_truth": float(qlike(1.7, 1.7)), "qlike_min_positive": float(np.min(qlike(1.0, grid[grid != 1.0]))),
        "qlike_expected_loss_minimised_at_mean": float(grid[int(np.argmin(expected_loss))]),
        "realised_mean": float(draws.mean()),
    }


# --------------------------------------------------------------------------- 3. lookahead

def lookahead_checks(rng: np.random.Generator) -> dict:
    r, dates, _ = cs.load_returns()
    t = 756
    clean = cs.base_estimates(r, t, 504)
    poisoned = r.copy()
    poisoned[t:] = rng.normal(0, 0.5, poisoned[t:].shape)  # wild future data
    dirty = cs.base_estimates(poisoned, t, 504)
    # Copying the array alone moves results by ~1e-15 (BLAS summation order), so compare to a
    # relative 1e-12 and report the copy-only noise floor next to the poisoned-future difference.
    copied = cs.base_estimates(r.copy(), t, 504)
    rel = lambda a, b: float(np.abs(a - b).max() / np.abs(a).max())  # noqa: E731
    poisoned_diff = max(rel(clean["covs"][k], dirty["covs"][k]) for k in clean["covs"])
    copy_diff = max(rel(clean["covs"][k], copied["covs"][k]) for k in clean["covs"])
    estimates_unchanged = poisoned_diff < 1e-12 and rel(clean["mu"], dirty["mu"]) < 1e-12

    history = {s: rng.random(len(cs.ALPHAS)) for s in range(252, t - 20, 21)}
    base_alpha = cs.choose_alpha(history, t, 12)
    leaked = dict(history)
    leaked[t - 20] = np.where(np.arange(len(cs.ALPHAS)) == 3, -1e9, 1e9)  # hold ends after t: must be ignored
    leaked[t] = leaked[t - 20]
    alpha_ignores_unfinished_holds = cs.choose_alpha(leaked, t, 12) == base_alpha

    grid = cs.grid_dates(len(r))
    validation = cs.split(grid, dates, (2023,))
    test = cs.split(grid, dates, cs.TEST_YEARS)
    last_validation_hold_end = validation[-1] + cs.HOLD - 1
    return {
        "estimates_use_only_data_before_t": bool(estimates_unchanged),
        "max_rel_diff_future_poisoned": poisoned_diff, "max_rel_diff_copy_only": copy_diff,
        "alpha_uses_only_completed_holds": bool(alpha_ignores_unfinished_holds),
        "validation_rebalances": len(validation), "test_rebalances": len(test),
        "last_validation_hold_end": str(dates[last_validation_hold_end].date()),
        "first_test_rebalance": str(dates[test[0]].date()),
        "validation_holds_end_before_test": bool(last_validation_hold_end < test[0]),
        "realised_variance_window": "r[t : t+21] (evaluation only, after the estimate)",
    }


def main() -> None:
    rng = np.random.default_rng(SEED)
    out = {"seed": SEED, "formulas": formula_checks(rng), "lookahead": lookahead_checks(rng),
           "dm_size": [dm_size(20000, rng, 0.0), dm_size(20000, rng, 0.5)],
           "lw_variance_test": [lw_size_power(500, 499, rng, 1.0, 0.98), lw_size_power(500, 499, rng, 1.0, 0.8),
                                lw_size_power(300, 499, rng, 0.978, 0.98), lw_size_power(300, 499, rng, 0.968, 0.98)]}
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
