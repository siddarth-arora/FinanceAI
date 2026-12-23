"""Framework diagram for the paper (vector PDF), drawn at its printed size.

    python -m experiments.robust_claims.diagram

Three bands: the deterministic computation (blue), the verification of what a
language model writes (dashed orange model, grey layers) and the resulting
explanation. The glyphs are schematic and the example sentences illustrative:
the return paths are a seeded random walk, and the frontier, weights,
resampling grid and isotonic map are drawn shapes, not results. Layout units
are inches, so font sizes are the printed sizes.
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
SHADES = ["#257de0", "#5c9de8", "#93bff1", "#c6ddf8"]
PALE = "#b9d3f3"

W, H = TEXT_WIDTH_IN, 2.56
COLS = 6
BW = 0.70
GAP = (W - 0.04 - COLS * BW) / (COLS - 1)
ROW1 = (1.62, 0.92)  # y, height (inches)
ROW2 = (0.78, 0.62)
ROW3 = (0.02, 0.62)
TITLE = 6.8
NOTE = 6.0


def col_x(i: float) -> float:
    return 0.02 + i * (BW + GAP)


def span(i: int, j: int) -> tuple[float, float]:
    """x and width of a box covering columns i..j."""
    return col_x(i), col_x(j) + BW - col_x(i)


def box(ax, x, w, row, title, kind, dashed=False):
    y, h = row
    fill, edge = kind
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.05",
                                fc=fill, ec=edge, lw=0.9, ls=(0, (3, 1.6)) if dashed else "-"))
    if title:
        ax.text(x + w / 2, y + h - 0.06, title, ha="center", va="top", fontsize=TITLE, weight="bold",
                color=INK)
    return x, y, w, h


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


# --- band 1: deterministic computation ----------------------------------------------------------

def glyph_returns(ax, x, y, w, h):
    rng = np.random.default_rng(7)
    t = np.linspace(0, 1, 60)
    for k, colour in enumerate((BLUE, INK2, GREY)):
        path = np.cumsum(rng.normal(0.006 * (k + 1), 0.03, t.size))
        path = (path - path.min()) / (np.ptp(path) or 1)
        ax.plot(x + 0.07 + t * (w - 0.14), y + 0.33 + path * (h - 0.66), color=colour, lw=0.7)
    ax.annotate("", xy=(x + w - 0.07, y + 0.24), xytext=(x + 0.07, y + 0.24),
                arrowprops=dict(arrowstyle="<->", lw=0.6, color=INK2, shrinkA=0, shrinkB=0,
                                mutation_scale=5))
    note(ax, x + w / 2, y + 0.1, "$W$ days before $t$")


def glyph_frontier(ax, x, y, w, h):
    ox, oy = x + 0.12, y + 0.22
    ax.plot([ox, ox, x + w - 0.06], [y + h - 0.27, oy, oy], color=GREY, lw=0.5)
    note(ax, ox - 0.05, y + h / 2 + 0.02, "$\\mu$")
    note(ax, x + w - 0.07, oy + 0.05, "$\\sigma$")
    s = np.linspace(0, 1, 40)
    fx = ox + 0.05 + 0.42 * ((s - 0.22) / 0.78) ** 2
    fy = oy + 0.05 + s * (h - 0.58)
    ax.plot(fx, fy, color=BLUE, lw=0.9)
    gmv = int(np.argmin(fx))
    ax.add_patch(Circle((fx[gmv], fy[gmv]), 0.02, fc=INK, ec="none", zorder=3))
    note(ax, fx[gmv] + 0.06, fy[gmv] - 0.03, "GMV", ha="left")
    ax.add_patch(Circle((fx[31], fy[31]), 0.02, fc=INK, ec="none", zorder=3))
    note(ax, fx[31] - 0.04, fy[31] + 0.04, "MS", ha="right")
    ex, ey = fx[22] + 0.17, fy[22] - 0.04
    ax.add_patch(Circle((ex, ey), 0.02, fc="white", ec=INK, lw=0.6, zorder=3))
    note(ax, ex + 0.04, ey, "EW", ha="left")
    note(ax, x + w / 2, y + 0.08, "$\\hat{\\mu},\\hat{\\Sigma}$, frontier")


def glyph_weights(ax, x, y, w, h):
    rows = (("EW", np.full(4, 0.25)), ("GMV", np.array([0.55, 0.25, 0.15, 0.05])),
            ("MS", np.array([0.7, 0.3, 0.0, 0.0])))
    x0, x1 = x + 0.25, x + w - 0.06
    for k, (name, weights) in enumerate(rows):
        yy = y + h - 0.38 - k * 0.15
        note(ax, x0 - 0.03, yy + 0.04, name, ha="right", fontsize=5.6)
        left = x0
        for n, share in enumerate(weights):
            if share <= 0:
                continue
            ax.add_patch(Rectangle((left, yy), share * (x1 - x0), 0.08, fc=SHADES[n], ec="white", lw=0.5))
            left += share * (x1 - x0)
    note(ax, x + w / 2, y + 0.1, "weights $\\mathbf{w}_p$")


def glyph_claims(ax, x, y, w, h):
    chips = (("alloc.", "largest $w_i$"), ("risk", "$\\sigma_i<\\sigma_j$"), ("return", "$\\mu_i>\\mu_j$"))
    for k, (family, label) in enumerate(chips):
        cy = y + h - 0.33 - k * 0.15
        ax.add_patch(FancyBboxPatch((x + 0.05, cy - 0.055), w - 0.1, 0.11,
                                    boxstyle="round,pad=0,rounding_size=0.035", fc="white", ec=PALE, lw=0.6))
        note(ax, x + 0.08, cy, family, ha="left", fontsize=5.2)
        note(ax, x + w - 0.08, cy, label, ha="right", color=INK, fontsize=5.8)
    note(ax, x + w / 2, y + 0.1, "true in $A(X_t)$")


def glyph_bootstrap(ax, x, y, w, h):
    rng = np.random.default_rng(3)
    x0, x1 = x + 0.07, x + w - 0.07
    for r in range(3):
        yy = y + h - 0.33 - r * 0.07
        cuts = np.concatenate(([0], np.sort(rng.uniform(0.1, 0.9, 3)), [1]))
        order = rng.permutation(4) if r else np.arange(4)
        for k in range(4):
            ax.add_patch(Rectangle((x0 + cuts[k] * (x1 - x0), yy), (cuts[k + 1] - cuts[k]) * (x1 - x0), 0.045,
                                   fc=SHADES[order[k]], ec="white", lw=0.5))
    note(ax, x + w / 2, y + h - 0.53, "re-optimise", fontsize=5.6, color=INK)
    held = rng.permutation(np.r_[np.ones(16), np.zeros(4)].astype(bool))
    step = (x1 - x0) / 10
    for k in range(20):
        ax.add_patch(Rectangle((x0 + (k % 10) * step + 0.006, y + 0.2 + (k // 10) * 0.058), step - 0.014,
                               step - 0.014, fc=INK if held[k] else "white", ec=INK, lw=0.4))
    note(ax, x + w / 2, y + 0.1, "support $\\rho$")


def glyph_calibration(ax, x, y, w, h):
    gx0, gy0, gw, gh = x + 0.16, y + 0.24, w - 0.24, h - 0.56
    ax.plot([gx0, gx0, gx0 + gw], [gy0 + gh, gy0, gy0], color=GREY, lw=0.5)
    sx = np.array([0, 0.3, 0.3, 0.55, 0.55, 0.78, 0.78, 1.0])
    sy = np.array([0.12, 0.12, 0.3, 0.3, 0.62, 0.62, 0.92, 0.92])
    ax.plot(gx0 + sx * gw, gy0 + sy * gh, color=BLUE, lw=0.9)
    ax.plot([gx0, gx0 + gw], [gy0 + 0.75 * gh] * 2, color=INK, lw=0.6, ls=(0, (2, 1.4)))
    note(ax, gx0 - 0.03, gy0 + 0.75 * gh, "$\\tau_G$", ha="right")
    note(ax, x + w / 2, y + 0.1, "$\\hat p=g_G(\\rho)$")


# --- band 2: verification -------------------------------------------------------------------------

def glyph_model(ax, x, y, w, h):
    bx, by, bw, bh = x + 0.06, y + 0.24, w - 0.12, h - 0.46
    ax.add_patch(FancyBboxPatch((bx, by), bw, bh, boxstyle="round,pad=0,rounding_size=0.05", fc="white",
                                ec=ORANGE, lw=0.6, zorder=2))
    ax.add_patch(Polygon([(bx + 0.14, by + 0.01), (bx + 0.24, by + 0.01), (bx + 0.1, by - 0.07)], closed=True,
                         fc="white", ec=ORANGE, lw=0.6, zorder=1))
    note(ax, bx + bw / 2, by + bh / 2, "\u201cUtilities is the largest holding of GMV;\nits volatility is the lowest \u2026\u201d",
         color=INK, fontsize=5.5, style="italic", zorder=4, linespacing=1.25)
    note(ax, x + w / 2, y + 0.1, "prose $a$ and typed claims $\\varphi_j$")


def glyph_check(ax, x, y, w, h, main, sub):
    note(ax, x + w / 2, y + h / 2 - 0.02, main, color=INK, fontsize=6.3, linespacing=1.3)
    note(ax, x + w / 2, y + 0.1, sub)


# --- band 3: explanation --------------------------------------------------------------------------

def marker(ax, cx, cy, kind, r=0.04):
    if kind == "stated":
        ax.add_patch(Circle((cx, cy), r, fc=INK, ec=INK, lw=0.6))
    elif kind == "qualified":
        ax.add_patch(Circle((cx, cy), r, fc="white", ec=INK, lw=0.6))
        ax.add_patch(Wedge((cx, cy), r, 90, 270, fc=INK, ec=INK, lw=0.6))
    else:
        d = 0.033
        ax.plot([cx - d, cx + d], [cy - d, cy + d], color=INK, lw=0.9)
        ax.plot([cx - d, cx + d], [cy + d, cy - d], color=INK, lw=0.9)


def card(ax, x, y, kind, head, text):
    marker(ax, x + 0.05, y, kind, r=0.035)
    note(ax, x + 0.12, y, head, ha="left", color=INK, fontsize=6.2)
    note(ax, x + 0.03, y - 0.07, text, ha="left", va="top", color=INK2, fontsize=5.7, style="italic",
         linespacing=1.2)


def glyph_output(ax, x, y, w, h):
    """Verdicts under the layer that issues them; the sentences are illustrative."""
    top = y + h - 0.11
    note(ax, col_x(0) + 0.06, top, "Explanation", ha="left", color=INK, fontsize=TITLE, weight="bold")
    note(ax, col_x(0) + 0.06, top - 0.11, "one verdict per typed claim;\nthe qualifier is written in code,\n"
         "not by the model", ha="left", va="top", color=INK2, fontsize=5.8, linespacing=1.2)
    for c in (2, 4):
        xx = col_x(c) - GAP / 2
        ax.plot([xx, xx], [y + 0.06, y + h - 0.06], color="#d6d5d1", lw=0.6)
    card(ax, col_x(2), top, "rejected", "Rejected: fails L1 or L2",
         "\u201cTechnology is the largest\nholding of GMV.\u201d  (false in sample)")
    card(ax, col_x(4), top, "stated", "Stated: $\\hat p\\geq\\tau_G$",
         "\u201cUtilities is the largest holding of GMV.\u201d")
    card(ax, col_x(4), top - 0.225, "qualified", "Qualified: $\\hat p<\\tau_G$",
         "\u201cEnergy returned more than utilities.\nThis held in 61% of resampled histories \u2026\u201d")


def main() -> None:
    style()
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    titles = ("Historical data", "MPT analysis", "Portfolios", "Claims $C_t$", "Bootstrap", "Calibration")
    glyphs = (glyph_returns, glyph_frontier, glyph_weights, glyph_claims, glyph_bootstrap, glyph_calibration)
    for i, (title, glyph) in enumerate(zip(titles, glyphs)):
        glyph(ax, *box(ax, col_x(i), BW, ROW1, title, DET))
    lm = box(ax, *span(0, 1), ROW2, "Language model", LLM, dashed=True)
    glyph_model(ax, *lm)
    l1 = box(ax, col_x(2), BW, ROW2, "L1 numeric", VER)
    glyph_check(ax, *l1, "numbers in $a$\n$\\subseteq$ facts", "grounded")
    l2 = box(ax, col_x(3), BW, ROW2, "L2 semantic", VER)
    glyph_check(ax, *l2, "$\\varphi_j(A(X_t))=1$", "true in sample")
    l3 = box(ax, *span(4, 5), ROW2, "L3 robustness", VER)
    glyph_check(ax, *l3, "$\\hat p(\\varphi_j)=g_G(\\rho(\\varphi_j))$ vs. $\\tau_G$", "state or qualify")
    out = box(ax, *span(0, 5), ROW3, None, OUT)
    glyph_output(ax, *out)
    y1 = ROW1[0] + 0.5 * ROW1[1]
    for i in range(COLS - 1):
        arrow(ax, col_x(i) + BW, y1, col_x(i + 1), y1)
    y2 = ROW2[0] + 0.5 * ROW2[1]
    for x0, x1 in ((lm[0] + lm[2], l1[0]), (l1[0] + l1[2], l2[0]), (l2[0] + l2[2], l3[0])):
        arrow(ax, x0, y2, x1, y2)
    top, bottom = ROW1[0], ROW2[0] + ROW2[1]
    for i, label in ((1, "figures"), (2, "facts"), (3, "$C_t$"), (4, "$\\rho$"), (5, "$g_G,\\tau_G$")):
        arrow(ax, col_x(i) + BW / 2, top, col_x(i) + BW / 2, bottom, label)
    for layer in (l1, l2, l3):
        arrow(ax, layer[0] + layer[2] / 2, ROW2[0], layer[0] + layer[2] / 2, ROW3[0] + ROW3[1])
    fig.savefig(FIG / "framework.pdf", bbox_inches=None)
    plt.close(fig)


if __name__ == "__main__":
    main()
