"""Framework diagram for the paper (vector PDF).

    python -m experiments.robust_claims.diagram
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from experiments.robust_claims.figures import FIG, INK, INK2, style  # noqa: E402

DET = ("#e8f1fc", "#257de0")      # deterministic computation: fill, edge
LLM = ("#ffffff", "#f47230")      # language model: dashed edge
VER = ("#ececea", "#52514e")      # verification
OUT = ("#ffffff", "#191919")      # output


def box(ax, x, y, w, h, title, body, kind, dashed=False):
    fill, edge = kind
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                                fc=fill, ec=edge, lw=1.1, ls=(0, (4, 2)) if dashed else "-"))
    ax.text(x + w / 2, y + h - 0.16, title, ha="center", va="top", fontsize=7.6, weight="bold", color=INK)
    ax.text(x + w / 2, y + h / 2 - 0.12, body, ha="center", va="center", fontsize=6.6, color=INK2,
            linespacing=1.25)


def arrow(ax, x0, y0, x1, y1, text=None, dashed=False, color=INK2, rad=0.0):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8, lw=0.9,
                                 color=color, ls=(0, (3, 2)) if dashed else "-",
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 0.1, text, ha="center", va="bottom", fontsize=6.2,
                color=color, style="italic")


def main() -> None:
    style()
    fig, ax = plt.subplots(figsize=(7.0, 3.05))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 6.1)
    ax.axis("off")
    # Top row: estimation and resampling (deterministic).
    box(ax, 0.1, 3.7, 2.6, 1.9, "Window $X_t$", "daily returns\n$[t-W,\\,t)$\n(no look-ahead)", DET)
    box(ax, 3.2, 3.7, 3.0, 1.9, "Analysis $A(X_t)$", "$\\hat\\mu,\\hat\\Sigma$; EW, GMV, MS\nunchanged SLSQP\noptimiser", DET)
    box(ax, 6.7, 3.7, 3.2, 1.9, "Claim catalogue $C_t$", "typed predicates true\nin $A(X_t)$: allocation,\nrisk, return", DET)
    box(ax, 10.4, 3.7, 3.5, 1.9, "Pipeline bootstrap", "$X^{*}_b\\sim$ stationary blocks\nre-optimise $A(X^{*}_b)$\n$\\rho(\\varphi)=$ share holding", DET)
    arrow(ax, 2.7, 4.65, 3.2, 4.65)
    arrow(ax, 6.2, 4.65, 6.7, 4.65)
    arrow(ax, 9.9, 4.65, 10.4, 4.65)
    # Bottom row: model claims, verification, calibration, output.
    box(ax, 0.1, 0.5, 2.6, 2.3, "Language model", "prose $a$ and typed\nclaims $\\{\\varphi_j\\}$\n(closed schema)", LLM,
        dashed=True)
    box(ax, 3.2, 0.5, 3.0, 2.3, "Three-layer verifier",
        "L1 numbers in $a$ $\\subseteq$ source\nL2 $\\varphi_j(A(X_t))=1$\nL3 support $\\rho(\\varphi_j)$", VER)
    box(ax, 6.7, 0.5, 3.2, 2.3, "Calibration $g_G$",
        "isotonic map $\\rho\\to$ P(valid)\nfitted on an earlier\nperiod; threshold $\\tau_G$", VER)
    box(ax, 10.4, 0.5, 3.5, 2.3, "Explanation",
        "stated if $g_G(\\rho)\\geq\\tau_G$\nqualified otherwise\n(Python-written qualifier)\nrejected if L1/L2 fail", OUT)
    arrow(ax, 4.7, 3.7, 4.7, 2.8)
    arrow(ax, 12.15, 3.7, 6.0, 2.8)
    ax.text(9.4, 3.17, "support of each claim", ha="center", va="top", fontsize=6.2, color=INK2, style="italic", rotation=-6)
    arrow(ax, 2.7, 1.65, 3.2, 1.65)
    arrow(ax, 6.2, 1.65, 6.7, 1.65)
    arrow(ax, 9.9, 1.65, 10.4, 1.65)
    ax.text(8.3, 0.12, "Outcome $Y_H(\\varphi)$: persistence at $t+H$ (allocation) or realisation on $[t,t+H)$ "
            "(risk, return) labels the calibration period", ha="center", fontsize=6.3, color=INK2, style="italic")
    fig.savefig(FIG / "framework.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
