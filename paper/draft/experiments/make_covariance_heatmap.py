"""Covariance heatmap of the deployed estimator (Figure 3 of the draft).

    python paper/draft/experiments/make_covariance_heatmap.py

Uses run_mpt_analysis().annual_covariance, the matrix the optimiser actually
receives: daily sample covariance (N-1 denominator) multiplied by 252, tickers
in dataset order. Cells are printed in units of 10^-2 (annualised squared
decimal return). The colour scale is diverging and symmetric about zero, so a
cell's shade is proportional to its signed magnitude. Writes
figures/fig3_covariance_heatmap.{pdf,png} and results/covariance_matrix.csv.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(REPO))

import figstyle as fs  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from src.pipeline import run_mpt_analysis  # noqa: E402

SCALE = 100.0  # print covariances in units of 10^-2


def main() -> None:
    fs.apply()
    result = run_mpt_analysis()
    cov = result.annual_covariance
    tickers = list(cov.index)
    assert tickers == list(result.annual_expected_returns.index), "ticker order must match the dataset"
    m = cov.to_numpy()
    assert np.allclose(m, m.T), "covariance must be symmetric"
    cov.to_csv(DRAFT / "results" / "covariance_matrix.csv", float_format="%.10f")

    v = m * SCALE
    vmax = float(np.abs(v).max())
    # Explicit layout (inches): room for the ticker labels on the left and bottom, colour bar on the right.
    fw, fh = 5.6, 4.9
    fig = plt.figure(figsize=(fw, fh))
    ax = fig.add_axes([0.72 / fw, 0.62 / fh, 4.0 / fw, 4.0 / fh])
    cax = fig.add_axes([4.92 / fw, 0.62 / fh, 0.14 / fw, 4.0 / fh])
    im = ax.imshow(v, cmap="RdBu_r", norm=TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax))
    n = len(tickers)
    for i in range(n):
        for j in range(n):
            val = v[i, j]
            ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=9,
                    color="white" if abs(val) > 0.55 * vmax else fs.INK,
                    weight="bold" if i == j else "normal")
        ax.add_patch(Rectangle((i - 0.5, i - 0.5), 1, 1, fill=False, ec=fs.INK, lw=1.1))
    ax.set_xticks(range(n), tickers, rotation=45, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(n), tickers)
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, cax=cax)
    cb.set_label(r"Annualised covariance $\hat{\Sigma}_{ij}$ ($\times 10^{-2}$)")
    cb.ax.tick_params(labelsize=9)
    fs.save(fig, DRAFT / "figures", "fig3_covariance_heatmap")


if __name__ == "__main__":
    main()
