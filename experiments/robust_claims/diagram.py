"""Framework diagram for the paper (vector PDF), drawn at its printed size.

    python -m experiments.robust_claims.diagram

The glyphs inside the boxes are schematic: the return paths are a seeded random
walk and the frontier, resampling grid and isotonic map are illustrative shapes,
not results. Layout units are inches, so font sizes are the printed sizes.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle, Wedge  # noqa: E402

from experiments.robust_claims.figures import FIG, GREY, INK, INK2, SLOTS, TEXT_WIDTH_IN, style  # noqa: E402

BLUE, ORANGE = SLOTS[0], SLOTS[1]
DET = ("#eaf2fc", BLUE)        # deterministic computation: fill, edge
LLM = ("#ffffff", ORANGE)      # language model (dashed edge)
VER = ("#efefed", "#5f5e5a")   # verification layers
OUT = ("#ffffff", INK)         # output
PALE = "#b9d3f3"

W, H = TEXT_WIDTH_IN, 2.3
COLS = 5
BW = 0.82
GAP = (W - 0.04 - COLS * BW) / (COLS - 1)
TOP = (1.36, 0.92)   # y, height (inches)
BOT = (0.03, 0.88)
TITLE = 7.0
NOTE = 6.2


def col_x(i: int) -> float:
    return 0.02 + i * (BW + GAP)


def box(ax, i, row, title, kind, dashed=False):
    y, h = row
    fill, edge = kind
    ax.add_patch(FancyBboxPatch((col_x(i), y), BW, h, boxstyle="round,pad=0,rounding_size=0.05",
                                fc=fill, ec=edge, lw=0.9, ls=(0, (3, 1.6)) if dashed else "-"))
    ax.text(col_x(i) + BW / 2, y + h - 0.06, title, ha="center", va="top", fontsize=TITLE, weight="bold",
            color=INK)
    return col_x(i), y, BW, h


def note(ax, x, y, text, **kw):
    kw.setdefault("ha", "center")
    kw.setdefault("va", "center")
    kw.setdefault("fontsize", NOTE)
    kw.setdefault("color", INK2)
    ax.text(x, y, text, **kw)


def arrow(ax, x0, y0, x1, y1, label=None):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=6.5, lw=0.8,
                                 color=INK2, shrinkA=0, shrinkB=0))
    if label:
        note(ax, (x0 + x1) / 2 + 0.04, (y0 + y1) / 2, label, ha="left")


# --- glyphs (schematic) -----------------------------------------------------------------------

def glyph_window(ax, x, y, w, h):
    rng = np.random.default_rng(7)
    t = np.linspace(0, 1, 60)
    for k, colour in enumerate((BLUE, INK2, GREY)):
        path = np.cumsum(rng.normal(0.006 * (k + 1), 0.03, t.size))
        path = (path - path.min()) / (np.ptp(path) or 1)
        ax.plot(x + 0.08 + t * (w - 0.16), y + 0.27 + path * (h - 0.6), color=colour, lw=0.7)
    ax.annotate("", xy=(x + w - 0.08, y + 0.19), xytext=(x + 0.08, y + 0.19),
                arrowprops=dict(arrowstyle="<->", lw=0.6, color=INK2, shrinkA=0, shrinkB=0,
                                mutation_scale=5))
    note(ax, x + w / 2, y + 0.09, "$W$ days before $t$")


def glyph_analysis(ax, x, y, w, h):
    ox, oy = x + 0.13, y + 0.17                      # axes origin
    ax.plot([ox, ox, x + w - 0.07], [y + h - 0.25, oy, oy], color=GREY, lw=0.5)
    note(ax, ox - 0.05, y + h / 2 - 0.02, "$\\mu$")
    note(ax, x + w - 0.09, oy - 0.07, "$\\sigma$")
    s = np.linspace(0, 1, 40)
    fx = ox + 0.06 + 0.5 * ((s - 0.22) / 0.78) ** 2
    fy = oy + 0.06 + s * (h - 0.52)
    ax.plot(fx, fy, color=BLUE, lw=0.9)
    gmv = int(np.argmin(fx))
    ax.add_patch(Circle((fx[gmv], fy[gmv]), 0.022, fc=INK, ec="none", zorder=3))
    note(ax, fx[gmv] + 0.07, fy[gmv] - 0.045, "GMV", ha="left")
    ax.add_patch(Circle((fx[31], fy[31]), 0.022, fc=INK, ec="none", zorder=3))
    note(ax, fx[31] - 0.04, fy[31] + 0.05, "MS", ha="right")
    ex, ey = fx[22] + 0.2, fy[22] - 0.01
    ax.add_patch(Circle((ex, ey), 0.022, fc="white", ec=INK, lw=0.6, zorder=3))
    note(ax, ex + 0.05, ey - 0.01, "EW", ha="left")


def glyph_claims(ax, x, y, w, h):
    chips = ("top holding", "$\\sigma_i<\\sigma_j$", "$\\mu_i>\\mu_j$")
    for k, label in enumerate(chips):
        cy = y + h - 0.32 - k * 0.165
        ax.add_patch(FancyBboxPatch((x + 0.1, cy - 0.062), w - 0.2, 0.124,
                                    boxstyle="round,pad=0,rounding_size=0.04", fc="white", ec=PALE, lw=0.6))
        note(ax, x + w / 2, cy, label, color=INK)
    note(ax, x + w / 2, y + 0.09, "true in $A(X_t)$")


def glyph_bootstrap(ax, x, y, w, h):
    rng = np.random.default_rng(3)
    shades = ["#257de0", "#5c9de8", "#93bff1", "#c6ddf8"]
    x0, x1 = x + 0.08, x + w - 0.08
    for r in range(3):
        yy = y + h - 0.33 - r * 0.08
        cuts = np.concatenate(([0], np.sort(rng.uniform(0.1, 0.9, 3)), [1]))
        order = rng.permutation(4) if r else np.arange(4)
        for k in range(4):
            ax.add_patch(Rectangle((x0 + cuts[k] * (x1 - x0), yy), (cuts[k + 1] - cuts[k]) * (x1 - x0), 0.05,
                                   fc=shades[order[k]], ec="white", lw=0.5))
    held = rng.permutation(np.r_[np.ones(16), np.zeros(4)].astype(bool))
    step = (x1 - x0) / 10
    for k in range(20):
        ax.add_patch(Rectangle((x0 + (k % 10) * step + 0.006, y + 0.2 + (k // 10) * 0.065), step - 0.016,
                               step - 0.016, fc=INK if held[k] else "white", ec=INK, lw=0.4))
    note(ax, x + w / 2, y + 0.09, "$\\rho$ = share true")


def glyph_calibration(ax, x, y, w, h):
    gx0, gy0, gw, gh = x + 0.17, y + 0.2, w - 0.27, h - 0.5
    ax.plot([gx0, gx0, gx0 + gw], [gy0 + gh, gy0, gy0], color=GREY, lw=0.5)
    sx = np.array([0, 0.3, 0.3, 0.55, 0.55, 0.78, 0.78, 1.0])
    sy = np.array([0.12, 0.12, 0.3, 0.3, 0.62, 0.62, 0.92, 0.92])
    ax.plot(gx0 + sx * gw, gy0 + sy * gh, color=BLUE, lw=0.9)
    ax.plot([gx0, gx0 + gw], [gy0 + 0.75 * gh] * 2, color=INK, lw=0.6, ls=(0, (2, 1.4)))
    note(ax, gx0 - 0.03, gy0 + 0.75 * gh, "$\\tau_G$", ha="right")
    note(ax, x + w / 2, y + 0.09, "$\\hat p=g_G(\\rho)$")


def glyph_model(ax, x, y, w, h):
    bx, by, bw, bh = x + 0.1, y + 0.33, w - 0.2, h - 0.62
    ax.add_patch(FancyBboxPatch((bx, by), bw, bh, boxstyle="round,pad=0,rounding_size=0.05", fc="white",
                                ec=ORANGE, lw=0.6, zorder=2))
    ax.add_patch(Polygon([(bx + 0.12, by + 0.01), (bx + 0.21, by + 0.01), (bx + 0.09, by - 0.08)], closed=True,
                         fc="white", ec=ORANGE, lw=0.6, zorder=1))
    for k, frac in enumerate((0.85, 0.6, 0.75)):
        ax.plot([bx + 0.07, bx + 0.07 + frac * (bw - 0.14)], [by + bh - 0.07 - k * 0.07] * 2, color=GREY,
                lw=1.3, solid_capstyle="round", zorder=3)
    note(ax, x + w / 2, y + 0.1, "prose $a$, claims $\\varphi_j$")


def glyph_check(ax, x, y, w, h, main, sub):
    note(ax, x + w / 2, y + h / 2 + 0.02, main, color=INK, fontsize=6.6, linespacing=1.3)
    note(ax, x + w / 2, y + 0.1, sub)


def glyph_output(ax, x, y, w, h):
    rows = (("stated", "$\\hat p\\geq\\tau_G$", "full"),
            ("qualified", "$\\hat p<\\tau_G$", "half"),
            ("rejected", "fails L1 or L2", "none"))
    r = 0.04
    for k, (name, cond, fill) in enumerate(rows):
        cy = y + h - 0.29 - k * 0.205
        cx = x + 0.12
        if fill == "full":
            ax.add_patch(Circle((cx, cy), r, fc=INK, ec=INK, lw=0.6))
        elif fill == "half":
            ax.add_patch(Circle((cx, cy), r, fc="white", ec=INK, lw=0.6))
            ax.add_patch(Wedge((cx, cy), r, 90, 270, fc=INK, ec=INK, lw=0.6))
        else:
            d = 0.033
            ax.plot([cx - d, cx + d], [cy - d, cy + d], color=INK, lw=0.9)
            ax.plot([cx - d, cx + d], [cy + d, cy - d], color=INK, lw=0.9)
        note(ax, cx + 0.08, cy + 0.042, name, ha="left", color=INK)
        note(ax, cx + 0.08, cy - 0.052, cond, ha="left", fontsize=5.8)


def main() -> None:
    style()
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    top = [box(ax, 0, TOP, "Window $X_t$", DET), box(ax, 1, TOP, "Analysis $A$", DET),
           box(ax, 2, TOP, "Claims $C_t$", DET), box(ax, 3, TOP, "Bootstrap", DET),
           box(ax, 4, TOP, "Calibration", DET)]
    for glyph, geometry in zip((glyph_window, glyph_analysis, glyph_claims, glyph_bootstrap, glyph_calibration),
                               top):
        glyph(ax, *geometry)
    bot = [box(ax, 0, BOT, "Language model", LLM, dashed=True), box(ax, 1, BOT, "L1 numeric", VER),
           box(ax, 2, BOT, "L2 semantic", VER), box(ax, 3, BOT, "L3 robustness", VER),
           box(ax, 4, BOT, "Explanation", OUT)]
    glyph_model(ax, *bot[0])
    glyph_check(ax, *bot[1], "numbers in $a$\n$\\subseteq$ facts", "grounded")
    glyph_check(ax, *bot[2], "$\\varphi_j(A)=1$", "true in sample")
    glyph_check(ax, *bot[3], "$\\rho(\\varphi_j),\\ \\hat p(\\varphi_j)$", "support attached")
    glyph_output(ax, *bot[4])
    y_top = TOP[0] + 0.5 * TOP[1] - 0.04
    y_bot = BOT[0] + 0.5 * BOT[1]
    for i in range(COLS - 1):
        arrow(ax, col_x(i) + BW, y_top, col_x(i + 1), y_top)
        arrow(ax, col_x(i) + BW, y_bot, col_x(i + 1), y_bot)
    for i, label in ((1, "facts"), (2, "$C_t$"), (3, "$\\rho$"), (4, "$g_G,\\tau_G$")):
        arrow(ax, col_x(i) + BW / 2, TOP[0], col_x(i) + BW / 2, BOT[0] + BOT[1], label)
    fig.savefig(FIG / "framework.pdf", bbox_inches=None)
    plt.close(fig)


if __name__ == "__main__":
    main()
