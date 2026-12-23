"""Figures for the conference paper, generated only from result files.

    python -m experiments.robust_claims.figures   # figures only; summary.json is not touched

Figures are drawn at the LNCS text width (122 mm), so the font sizes set here
are the printed sizes. Colour encodes the scorer and means the same in every
figure: blue = recalibrated pipeline-bootstrap support, orange = raw support,
aqua = half-split check, yellow = group base rate, black = observed validity
(or the truth-only verifier). These are the validated reference categorical
slots in fixed order; every series also has its own marker and line style so
that identity survives grayscale printing.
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
TEXT_WIDTH_IN = 122 / 25.4
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
GREY, INK, INK2, GRID = "#8a8984", "#191919", "#666666", "#e4e3df"
SHADE = "#f1f0ec"  # calibration period background
STYLE = {  # series -> (colour, marker, linestyle)
    "SB21+ISO": (SLOTS[0], "o", "-"), "SB21": (SLOTS[1], "s", "--"),
    "HALVES+ISO": (SLOTS[2], "^", "-."), "BASERATE": (SLOTS[3], "D", ":"), "GROUNDED": (INK, "x", "none"),
}
LABEL = {"SB21+ISO": "Recalibrated support", "SB21": "Raw support",
         "HALVES+ISO": "Half-split, recalibrated", "BASERATE": "Group base rate",
         "GROUNDED": "Truth only"}
FAMILY_TITLE = {"allocation": "Allocation", "risk": "Risk", "return": "Return"}


def style() -> None:
    matplotlib.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 7, "axes.titlesize": 7, "axes.labelsize": 7,
        "legend.fontsize": 6.5, "xtick.labelsize": 6.5, "ytick.labelsize": 6.5,
        "axes.edgecolor": GREY, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "axes.titlepad": 3, "axes.labelpad": 2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.1,
        "legend.handlelength": 2.2, "legend.columnspacing": 1.2, "legend.handletextpad": 0.5,
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42,
    })


def reliability_figure(tab: dict, path: Path) -> None:
    scores, test = tab["_scores"], tab["_test"]
    y = test["y_126"].to_numpy()
    fam = test["family"].to_numpy()
    fig, axes = plt.subplots(1, 3, figsize=(TEXT_WIDTH_IN, 1.78), sharey=True)
    fig.subplots_adjust(left=0.08, right=0.995, bottom=0.2, top=0.8, wspace=0.1)
    for ax, family in zip(axes, ("allocation", "risk", "return")):
        m = fam == family
        ax.plot([0, 1], [0, 1], color=GREY, lw=0.6, zorder=1)
        for name in ("SB21", "SB21+ISO", "HALVES+ISO"):
            colour, marker, ls = STYLE[name]
            rows = [r for r in reliability(scores[name][m], y[m], bins=10) if r["n"] >= 30]
            ax.plot([r["mean_score"] for r in rows], [r["valid_rate"] for r in rows], color=colour,
                    marker=marker, ms=2.8, ls=ls, label=LABEL[name], zorder=3)
        ax.plot([1.0], [y[m].mean()], color=INK, marker="x", ms=4.5, mew=1.1, ls="none",
                label=LABEL["GROUNDED"], zorder=4)
        ax.set_title(f"{FAMILY_TITLE[family]} ($n$ = {m.sum():,})")
        ax.set_xlim(-0.03, 1.03)
        ax.set_ylim(-0.03, 1.03)
        ax.set_xticks([0, 0.5, 1])
        ax.set_xticklabels(["0", "0.5", "1"])
        ax.set_yticks([0, 0.5, 1])
        ax.set_yticklabels(["0", "0.5", "1"])
    axes[1].set_xlabel("Forecast probability of validity")
    axes[0].set_ylabel("Observed validity")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.savefig(path)
    plt.close(fig)


def selective_figure(tab: dict, frame: pd.DataFrame, path: Path, operating_point: tuple[float, float]) -> None:
    scores, test = tab["_scores"], tab["_test"]
    y = test["y_126"].to_numpy()
    fig = plt.figure(figsize=(TEXT_WIDTH_IN, 1.82))
    left = fig.add_gridspec(1, 1, left=0.075, right=0.355, bottom=0.31, top=0.9)
    right = fig.add_gridspec(1, 3, left=0.43, right=0.995, bottom=0.31, top=0.9, wspace=0.1)
    ax1 = fig.add_subplot(left[0])
    for name in ("SB21+ISO", "HALVES+ISO", "BASERATE"):
        colour, marker, ls = STYLE[name]
        cov, risk, _ = risk_coverage(scores[name], y, points=41)
        ax1.plot(cov, 1 - risk, color=colour, ls=ls, marker=marker, ms=2.2, markevery=5, label=LABEL[name])
    ax1.axhline(y.mean(), color=INK, lw=0.8, ls=(0, (1, 1)), label="State all")
    cov_op, prec_op = operating_point
    ax1.plot([cov_op], [prec_op], marker="o", ms=5, mfc="white", mec=INK, mew=0.9, ls="none", zorder=5)
    ax1.annotate("$\\hat p\\geq\\tau_G$", (cov_op, prec_op), xytext=(cov_op + 0.12, prec_op + 0.04),
                 fontsize=6.3, color=INK, arrowprops=dict(arrowstyle="-", lw=0.5, color=INK2))
    ax1.set_xlim(-0.02, 1.02)
    ax1.set_ylim(0.66, 1.01)
    ax1.set_xticks([0, 0.5, 1])
    ax1.set_xticklabels(["0", "0.5", "1"])
    ax1.set_xlabel("Coverage")
    ax1.set_ylabel("Validity of stated claims")
    ax1.set_title("(a) Selective statement")
    handles, labels = ax1.get_legend_handles_labels()
    # (b)-(d) Yearly raw support (orange, dashed) and observed validity (black), one panel per family.
    f = frame[frame["y_126"] >= 0].copy()
    f["year"] = pd.to_datetime(f["date"]).dt.year
    first = None
    for n, family in enumerate(("allocation", "risk", "return")):
        ax = fig.add_subplot(right[n], sharey=first) if first else fig.add_subplot(right[n])
        first = first or ax
        sub = f[f["family"] == family].groupby("year")
        valid, support = sub["y_126"].mean(), sub["s_SB21"].mean()
        ax.axvspan(valid.index.min() - 1, 1999.5, color=SHADE, lw=0, zorder=0, label="Calibration period")
        ax.fill_between(support.index, valid.values, support.values, where=support.values >= valid.values,
                        color=SLOTS[1], alpha=0.15, lw=0, zorder=1)
        ax.plot(support.index, support.values, color=SLOTS[1], ls="--", lw=1.0, label="Raw support", zorder=2)
        ax.plot(valid.index, valid.values, color=INK, ls="-", lw=0.9, label="Observed validity", zorder=3)
        ax.set_xlim(valid.index.min() - 1, valid.index.max() + 1)
        ax.set_ylim(0, 1.03)
        ax.set_xticks([1980, 2000, 2020])
        ax.set_xticklabels(["1980", "2000", "2020"])
        ax.set_yticks([0, 0.5, 1])
        ax.set_title(f"({'bcd'[n]}) {FAMILY_TITLE[family]}")
        if n:
            ax.tick_params(labelleft=False)
        else:
            ax.set_yticklabels(["0", "0.5", "1"])
            ax.set_ylabel("Share of claims")
        if n == 1:
            ax.set_xlabel("Year of claim")
    h2, l2 = first.get_legend_handles_labels()
    fig.legend(handles + h2, labels + l2, loc="lower center", ncol=4, frameon=False, fontsize=6.3,
               bbox_to_anchor=(0.5, -0.01), columnspacing=1.4)
    fig.savefig(path)
    plt.close(fig)


def make_all(frame: pd.DataFrame, config: dict, tab: dict, summary: dict) -> None:
    style()
    FIG.mkdir(parents=True, exist_ok=True)
    reliability_figure(tab, FIG / "reliability.pdf")
    sel = summary["ff10_main"]["h126"]["selective"]["SB21+ISO"]
    selective_figure(tab, frame, FIG / "selective.pdf", (sel["coverage"], sel["precision"]))


def main() -> None:
    import json

    from experiments.robust_claims.analyse_results import H_MAIN, RESULTS, load, score_table

    summary = json.loads((RESULTS / "summary.json").read_text())
    frame, config = load("ff10_main")
    tab = score_table(frame, config, ["SB21", "HALVES"], H_MAIN)
    make_all(frame, config, tab, summary)


if __name__ == "__main__":
    main()
