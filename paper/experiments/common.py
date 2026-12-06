"""Shared helpers for the paper's experiment scripts.

The scripts only *consume* the baseline (src/) and the agent layer (agent/).
They never change a financial formula; alternative covariance estimators used
for the sensitivity study live here, outside the baseline, and are applied only
inside the experiments.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PAPER_DIR = REPO_ROOT / "paper"
FIG_DIR = PAPER_DIR / "figures"
RES_DIR = PAPER_DIR / "results"
FIG_DIR.mkdir(exist_ok=True)
RES_DIR.mkdir(exist_ok=True)

# Validated categorical slots (light mode) from the reference palette.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#8a8984"
GRID = "#e4e3df"


def set_style() -> None:
    import matplotlib as mpl

    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 9,
        "axes.titlesize": 9,
        "axes.labelsize": 9,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "xtick.color": INK_2,
        "ytick.color": INK_2,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "lines.linewidth": 1.6,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "pdf.fonttype": 42,
    })


# --------------------------------------------------------------------------
# Covariance estimators (daily); annualised by the caller with x252.
# --------------------------------------------------------------------------

def sample_cov(r: np.ndarray) -> np.ndarray:
    """Sample covariance with N-1 denominator (equals pandas .cov() up to float rounding)."""
    return np.cov(r, rowvar=False, ddof=1)


def ledoit_wolf_cov(r: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit and Wolf (2004) shrinkage towards a scaled identity.

    Returns the shrunk covariance and the estimated shrinkage intensity.
    """
    n, p = r.shape
    x = r - r.mean(axis=0)
    s = x.T @ x / n
    mu = np.trace(s) / p
    target = mu * np.eye(p)
    d2 = np.sum((s - target) ** 2) / p
    b_bar2 = 0.0
    for k in range(n):
        xk = x[k][:, None]
        b_bar2 += np.sum((xk @ xk.T - s) ** 2)
    b_bar2 = b_bar2 / (n ** 2) / p
    b2 = min(b_bar2, d2)
    delta = b2 / d2 if d2 > 0 else 1.0
    shrunk = delta * target + (1 - delta) * s
    # Rescale to the N-1 convention so levels are comparable with sample_cov.
    return shrunk * n / (n - 1), float(delta)


def ewma_cov(r: np.ndarray, lam: float = 0.94) -> np.ndarray:
    """Exponentially weighted covariance (RiskMetrics decay, normalised weights)."""
    n = r.shape[0]
    w = lam ** np.arange(n - 1, -1, -1)
    w = w / w.sum()
    mean = w @ r
    x = r - mean
    return (x * w[:, None]).T @ x


# --------------------------------------------------------------------------
# Performance statistics
# --------------------------------------------------------------------------

def perf_stats(daily: pd.Series | np.ndarray, rf: float, td: int = 252) -> dict[str, float]:
    d = np.asarray(daily, dtype=float)
    ann_ret = d.mean() * td
    ann_vol = d.std(ddof=1) * np.sqrt(td)
    wealth = np.cumprod(1 + d)
    peak = np.maximum.accumulate(wealth)
    mdd = float((wealth / peak - 1).min())
    years = len(d) / td
    return {
        "ann_return": float(ann_ret),
        "ann_vol": float(ann_vol),
        "sharpe": float((ann_ret - rf) / ann_vol),
        "max_drawdown": mdd,
        "cum_return": float(wealth[-1] - 1),
        "cagr": float(wealth[-1] ** (1 / years) - 1),
    }


def jk_memmel(a: np.ndarray, b: np.ndarray, rf_daily: float) -> tuple[float, float]:
    """Jobson-Korkie test with Memmel's (2003) correction: H0 Sharpe_a == Sharpe_b."""
    from scipy.stats import norm

    ea, eb = a - rf_daily, b - rf_daily
    t = len(ea)
    mi, mj = ea.mean(), eb.mean()
    si, sj = ea.std(ddof=1), eb.std(ddof=1)
    sij = np.cov(ea, eb, ddof=1)[0, 1]
    theta = (1 / t) * (2 * si**2 * sj**2 - 2 * si * sj * sij
                       + 0.5 * mi**2 * sj**2 + 0.5 * mj**2 * si**2
                       - (mi * mj / (2 * si * sj)) * (sij**2 + si**2 * sj**2))
    z = (sj * mi - si * mj) / np.sqrt(theta)
    return float(z), float(2 * (1 - norm.cdf(abs(z))))


def effective_n(w: np.ndarray) -> float:
    w = np.clip(np.asarray(w, dtype=float), 0, None)
    return float(1.0 / np.sum(w ** 2))


# --------------------------------------------------------------------------
# Covariance study helpers (paper/experiments/covariance_study.py).
# Additive only: sample_cov, ledoit_wolf_cov and ewma_cov above are unchanged.
# --------------------------------------------------------------------------

def assert_valid_cov(cov: np.ndarray, name: str = "covariance") -> np.ndarray:
    """Assert a covariance matrix is finite, symmetric and PSD. Never repairs it.

    Symmetry and PSD are checked to floating-point tolerance relative to the
    matrix scale, because BLAS products such as x.T @ x are symmetric only up
    to rounding.
    """
    cov = np.asarray(cov, dtype=float)
    assert cov.ndim == 2 and cov.shape[0] == cov.shape[1], f"{name}: not square {cov.shape}"
    assert np.isfinite(cov).all(), f"{name}: non-finite entries"
    scale = float(np.max(np.abs(cov)))
    assert scale > 0, f"{name}: zero matrix"
    asym = float(np.max(np.abs(cov - cov.T)))
    assert asym <= 1e-12 * scale, f"{name}: asymmetric (max |S-S'| = {asym:.3e})"
    eig = np.linalg.eigvalsh((cov + cov.T) / 2)  # symmetrised copy for the check only
    assert eig[0] >= -1e-12 * eig[-1], f"{name}: not PSD (min eigenvalue {eig[0]:.3e})"
    return cov


def ledoit_wolf_cc_cov(r: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit and Wolf (2003) shrinkage towards a constant-correlation target.

    "Honey, I Shrunk the Sample Covariance Matrix", J. Portfolio Management
    30(4), 2004. Closed form, following the authors' covCor reference code:
    target F has the sample variances on the diagonal and r_bar * s_i * s_j off
    it, where r_bar is the mean sample correlation. Intensity
    delta = clip((pi - rho) / gamma / n, 0, 1). Like ledoit_wolf_cov, the
    estimate is rescaled to the N-1 convention. Returns (cov, delta).
    """
    n, p = r.shape
    x = r - r.mean(axis=0)
    s = x.T @ x / n
    var = np.diag(s).copy()
    sd = np.sqrt(var)
    corr = s / np.outer(sd, sd)
    r_bar = (corr.sum() - p) / (p * (p - 1))
    target = r_bar * np.outer(sd, sd)
    np.fill_diagonal(target, var)

    y = x ** 2
    pi_mat = y.T @ y / n - s ** 2
    pi_hat = pi_mat.sum()
    rho_diag = np.trace(pi_mat)
    theta = (x ** 3).T @ x / n - var[:, None] * s
    np.fill_diagonal(theta, 0.0)
    rho_off = r_bar * np.sum(np.outer(1 / sd, sd) * theta)
    rho_hat = rho_diag + rho_off
    gamma_hat = np.sum((s - target) ** 2)
    kappa = (pi_hat - rho_hat) / gamma_hat if gamma_hat > 0 else np.inf
    delta = float(np.clip(kappa / n, 0.0, 1.0))
    shrunk = delta * target + (1 - delta) * s
    return shrunk * n / (n - 1), delta


def ewma_weights(n: int, lam: float) -> np.ndarray:
    """Normalised EWMA weights used by ewma_cov (oldest first, sum to 1)."""
    w = lam ** np.arange(n - 1, -1, -1)
    return w / w.sum()


def qlike(realised: np.ndarray | float, predicted: np.ndarray | float) -> np.ndarray:
    """Patton (2011) QLIKE loss r/h - log(r/h) - 1; zero iff h == r."""
    ratio = np.asarray(realised, dtype=float) / np.asarray(predicted, dtype=float)
    return ratio - np.log(ratio) - 1.0


def stationary_bootstrap_indices(n: int, draws: int, block_mean: float,
                                 rng: np.random.Generator) -> np.ndarray:
    """Politis-Romano stationary bootstrap index matrix of shape (draws, n)."""
    p = 1.0 / block_mean
    idx = np.empty((draws, n), dtype=np.int64)
    idx[:, 0] = rng.integers(n, size=draws)
    restart = rng.random((draws, n)) < p
    fresh = rng.integers(n, size=(draws, n))
    for t in range(1, n):
        idx[:, t] = np.where(restart[:, t], fresh[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def hac_cov(y: np.ndarray, lag: int) -> np.ndarray:
    """Newey-West (Bartlett) long-run covariance of y (..., T, k), batched."""
    t = y.shape[-2]
    yc = y - y.mean(axis=-2, keepdims=True)
    out = np.einsum("...ti,...tj->...ij", yc, yc) / t
    for lag_ in range(1, lag + 1):
        g = np.einsum("...ti,...tj->...ij", yc[..., lag_:, :], yc[..., :-lag_, :]) / t
        out = out + (1 - lag_ / (lag + 1)) * (g + np.swapaxes(g, -1, -2))
    return out


def _log_var_ratio(a: np.ndarray, b: np.ndarray, lag: int) -> tuple[np.ndarray, np.ndarray]:
    """Delta-method log(var a / var b) and its HAC standard error (batched)."""
    y = np.stack([a, b, a ** 2, b ** 2], axis=-1)
    m = y.mean(axis=-2)
    va = m[..., 2] - m[..., 0] ** 2
    vb = m[..., 3] - m[..., 1] ** 2
    grad = np.stack([-2 * m[..., 0] / va, 2 * m[..., 1] / vb, 1 / va, -1 / vb], axis=-1)
    psi = hac_cov(y, lag)
    se = np.sqrt(np.einsum("...i,...ij,...j->...", grad, psi, grad) / a.shape[-1])
    return np.log(va) - np.log(vb), se


def lw_variance_test(a: np.ndarray, b: np.ndarray, idx: np.ndarray,
                     lag: int | None = None) -> dict[str, float]:
    """Ledoit and Wolf (2011) studentised bootstrap test of H0: var(a) == var(b).

    "Robust performance hypothesis testing with the variance", Wilmott 2011.
    Statistic: log variance ratio with a Newey-West (Bartlett) delta-method
    standard error. Paired resamples come from the caller's stationary
    bootstrap index matrix `idx`; in the bootstrap world each draw is
    re-studentised with the same HAC estimator. Two-sided p-value and a
    symmetric studentised 95% interval are returned.
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    t = len(a)
    if lag is None:
        lag = int(np.floor(4 * (t / 100) ** (2 / 9)))
    if np.array_equal(a, b):  # identical strategies: no difference to test
        return {"log_var_ratio": 0.0, "vol_ratio": 1.0, "se": 0.0, "t_stat": 0.0,
                "p_value": 1.0, "hac_lag": lag, "ci95_log_var_ratio": [0.0, 0.0],
                "ci95_vol_ratio": [1.0, 1.0], "identical_series": True}
    d, se = _log_var_ratio(a, b, lag)
    d_star, se_star = _log_var_ratio(a[idx], b[idx], lag)
    t_star = np.abs(d_star - d) / se_star
    t_obs = abs(d) / se
    p = (1 + np.sum(t_star >= t_obs)) / (len(t_star) + 1)
    q = float(np.quantile(t_star, 0.95))
    lo, hi = d - q * se, d + q * se
    return {"log_var_ratio": float(d), "vol_ratio": float(np.exp(d / 2)), "se": float(se),
            "t_stat": float(d / se), "p_value": float(p), "hac_lag": lag,
            "ci95_log_var_ratio": [float(lo), float(hi)],
            "ci95_vol_ratio": [float(np.exp(lo / 2)), float(np.exp(hi / 2))]}


def diebold_mariano(loss_a: np.ndarray, loss_b: np.ndarray, lag: int | None = None) -> dict[str, float]:
    """Diebold-Mariano test of equal mean loss with the Harvey-Leybourne-Newbold
    small-sample correction (h = 1) and a Newey-West variance; Student-t(T-1).
    Negative statistic means a has lower loss than b."""
    from scipy.stats import t as student_t

    d = np.asarray(loss_a, dtype=float) - np.asarray(loss_b, dtype=float)
    n = len(d)
    if lag is None:
        lag = int(np.floor(n ** (1 / 3)))
    if not np.any(d):
        return {"mean_loss_diff": 0.0, "dm_stat": 0.0, "p_value": 1.0, "n": n, "hac_lag": lag,
                "identical_losses": True}
    lrv = float(hac_cov(d[:, None], lag)[0, 0])
    stat = d.mean() / np.sqrt(lrv / n) * np.sqrt((n - 1) / n)
    p = 2 * (1 - student_t.cdf(abs(stat), df=n - 1))
    return {"mean_loss_diff": float(d.mean()), "dm_stat": float(stat), "p_value": float(p),
            "n": n, "hac_lag": lag}
