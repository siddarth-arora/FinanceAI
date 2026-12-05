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
    """Sample covariance with N-1 denominator (identical to pandas .cov())."""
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
