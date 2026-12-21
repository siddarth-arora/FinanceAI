"""Figures for the conference paper, generated only from result files.

Palette: the validated reference categorical slots (blue, orange, aqua, yellow)
in fixed order, plus grey for reference lines. Every series also has its own
marker and line style so that identity survives grayscale printing.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from robust_claims.calibration import reliability, risk_coverage  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
FIG = REPO / "conference_research" / "springer_paper" / "figures"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
GREY, INK, INK2, GRID = "#8a8984", "#191919", "#666666", "#e4e3df"
STYLE = {  # series -> (colour, marker, linestyle)
    "SB21+ISO": (SLOTS[0], "o", "-"), "SB21": (SLOTS[1], "s", "--"),
    "HALVES+ISO": (SLOTS[2], "^", "-."), "BASERATE": (SLOTS[3], "D", ":"), "GROUNDED": (INK, "x", "none"),
}
LABEL = {"SB21+ISO": "Pipeline bootstrap, recalibrated", "SB21": "Pipeline bootstrap, raw support",
         "HALVES+ISO": "Half-split check, recalibrated", "BASERATE": "Family base rate",
         "GROUNDED": "Truth-only verifier (state all)"}
FAMILY_TITLE = {"allocation": "Allocation claims", "risk": "Risk claims", "return": "Return claims"}


def style() -> None:
    matplotlib.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8,
        "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "axes.edgecolor": GREY, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.4,
        "savefig.bbox": "tight", "pdf.fonttype": 42,
    })


def reliability_figure(tab: dict, path: Path) -> None:
    scores, test = tab["_scores"], tab["_test"]
    y = test["y_126"].to_numpy()
    fam = test["family"].to_numpy()
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.45), sharey=True)
    for ax, family in zip(axes, ("allocation", "risk", "return")):
        m = fam == family
        ax.plot([0, 1], [0, 1], color=GREY, lw=0.8, ls="-", zorder=1)
        for name in ("SB21", "SB21+ISO", "HALVES+ISO"):
            colour, marker, ls = STYLE[name]
            rows = [r for r in reliability(scores[name][m], y[m], bins=10) if r["n"] >= 30]
            ax.plot([r["mean_score"] for r in rows], [r["valid_rate"] for r in rows], color=colour,
                    marker=marker, ms=3.5, ls=ls, label=LABEL[name], zorder=3)
        ax.plot([1.0], [y[m].mean()], color=INK, marker="x", ms=6, mew=1.4, ls="none",
                label=LABEL["GROUNDED"], zorder=4)
        ax.set_title(f"{FAMILY_TITLE[family]} (n = {m.sum():,})")
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.02)
        ax.set_xlabel("Forecast probability of validity")
    axes[0].set_ylabel("Observed out-of-sample validity")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.08))
    fig.savefig(path)
    plt.close(fig)


def selective_figure(tab: dict, frame: pd.DataFrame, path: Path) -> None:
    scores, test = tab["_scores"], tab["_test"]
    y = test["y_126"].to_numpy()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.1), gridspec_kw={"width_ratios": [1, 1.5]})
    for name in ("SB21+ISO", "HALVES+ISO", "BASERATE"):
        colour, marker, ls = STYLE[name]
        cov, risk, _ = risk_coverage(scores[name], y, points=41)
        ax1.plot(cov, 1 - risk, color=colour, ls=ls, marker=marker, ms=2.5, markevery=5, label=LABEL[name])
    ax1.axhline(y.mean(), color=INK, lw=0.9, ls=(0, (1, 1)), label="All true claims stated")
    ax1.set_xlabel("Coverage (share of claims stated)")
    ax1.set_ylabel("Validity of stated claims")
    ax1.set_title("(a) Validity vs. coverage, test period")
    ax1.legend(frameon=False, ncol=1, fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.24))
    # (b) Yearly mean support vs observed validity, whole sample, by family.
    f = frame[frame["y_126"] >= 0].copy()
    f["year"] = pd.to_datetime(f["date"]).dt.year
    handles = []
    for n, family in enumerate(("allocation", "risk", "return")):
        sub = f[f["family"] == family].groupby("year")
        colour = SLOTS[n]
        marker = ["o", "s", "^"][n]
        valid = sub["y_126"].mean()
        support = sub["s_SB21"].mean()
        h, = ax2.plot(valid.index, valid.values, color=colour, marker=marker, ms=2.5, ls="-",
                      label=f"{FAMILY_TITLE[family]}")
        ax2.plot(support.index, support.values, color=colour, ls="--", lw=1.0)
        handles.append(h)
    handles.append(plt.Line2D([], [], color=INK2, ls="-", label="observed validity"))
    handles.append(plt.Line2D([], [], color=INK2, ls="--", lw=1.0, label="mean raw support"))
    ax2.axvline(2000, color=GREY, lw=0.8)
    ax2.text(2000.8, 0.04, "test period", color=INK2, fontsize=7)
    ax2.text(1999.2, 0.04, "calibration", color=INK2, fontsize=7, ha="right")
    ax2.set_ylim(0, 1.02)
    ax2.set_xlabel("Year of claim")
    ax2.set_ylabel("Share of claims")
    ax2.set_title("(b) Raw support vs. realised validity over time")
    ax2.legend(handles=handles, frameon=False, ncol=3, fontsize=6.5, loc="upper center",
               bbox_to_anchor=(0.5, -0.24))
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def make_all(frame: pd.DataFrame, config: dict, tab: dict, summary: dict) -> None:
    style()
    FIG.mkdir(parents=True, exist_ok=True)
    reliability_figure(tab, FIG / "reliability.pdf")
    selective_figure(tab, frame, FIG / "selective.pdf")
