"""Shared figure style for the Digital Finance (Springer Nature sn-jnl) version.

Every figure is drawn at its printed size: TEXTWIDTH inches wide, the sn-jnl
text block (372 pt = 5.15 in), and saved without bbox cropping, so LaTeX
includes it at natural size and the font sizes below are the printed sizes.
Lettering is Arial (sans-serif), 8 to 9 pt throughout, as the journal asks.
Colours are the Okabe-Ito colour-blind-safe set used by the earlier draft
figures; every series also carries a line style, marker or hatch so the figures
survive grayscale printing. No artist uses transparency, so the EPS export is
identical to the PDF.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

TEXTWIDTH = 5.1  # inches; sn-jnl \textwidth is 372 pt = 5.15 in

OKABE = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
    "yellow": "#F0E442", "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7",
}
INK, INK2, MUTED, GRID = "#111111", "#404040", "#8C8C8C", "#E0E0E0"
# Vermillion darkened for text so that it keeps a contrast of at least 4.5:1 on white
# (#D55E00 itself is about 3.9:1 and is used only for lines and arrows).
WARN_TEXT = "#B34700"

# Diagram categories: (face, edge, line style). Distinguishable in grayscale by fill
# lightness and edge style, not by hue alone. Colours are those of the draft figures.
BOX = {
    "det": ("#E3ECF5", "#1F4E79", "-"),           # deterministic computation (blue-shaded)
    "llm": ("#FFFFFF", "#D55E00", (0, (4, 2))),   # language model (orange dashed outline)
    "check": ("#D4D4D4", "#262626", "-"),         # verification (grey-shaded)
    "out": ("#FFFFFF", "#262626", "-"),           # output (white, solid outline)
}
CATEGORY_LABELS = [("det", "Deterministic computation"), ("llm", "Language model"),
                   ("check", "Verification"), ("out", "Output")]

FS = 8.0       # base lettering (tick labels, annotations, diagram text)
FS_LAB = 8.5   # axis labels, diagram box titles, legends


def apply() -> None:
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
        "mathtext.fontset": "custom",
        "mathtext.rm": "Arial",
        "mathtext.it": "Arial:italic",
        "mathtext.bf": "Arial:bold",
        "mathtext.bfit": "Arial:bold:italic",
        "mathtext.sf": "Arial",
        "mathtext.cal": "cmsy10",
        "mathtext.fallback": "stixsans",
        "font.size": FS,
        "axes.titlesize": FS_LAB,
        "axes.titleweight": "bold",
        "axes.labelsize": FS_LAB,
        "xtick.labelsize": FS,
        "ytick.labelsize": FS,
        "legend.fontsize": FS,
        "axes.edgecolor": INK2,
        "axes.labelcolor": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "lines.linewidth": 1.3,
        "hatch.linewidth": 0.6,
        "legend.frameon": False,
        "savefig.dpi": 300,
        "savefig.bbox": None,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "ps.papersize": "a4",
    })


def save(fig, out_dir: Path, name: str) -> None:
    """Write NAME.pdf (vector), NAME.eps (vector) and NAME.png (preview)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / f"{name}.pdf")
    # Type 42 (TrueType) text in EPS is dropped by Ghostscript-based
    # converters, so the EPS embeds its glyphs as Type 3 outlines instead.
    with mpl.rc_context({"ps.fonttype": 3}):
        fig.savefig(out_dir / f"{name}.eps")
    fig.savefig(out_dir / f"{name}.png", dpi=300)
    plt.close(fig)
    print("saved", name, f"{fig.get_figwidth():.2f} x {fig.get_figheight():.2f} in")


def panel_label(ax, text, x=-0.02, y=1.0):
    """Bold panel letter at the top-left corner, outside the plotting area."""
    ax.text(x, y, text, transform=ax.transAxes, ha="right", va="bottom", fontsize=FS_LAB,
            weight="bold", color=INK)


# ----------------------------------------------------------------- diagrams
def canvas(width: float, height: float):
    """Axes in inch units, so layout coordinates match the printed page."""
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.axis("off")
    return fig, ax


def frame(ax, x, y, w, h, kind="det", lw=1.0):
    face, edge, ls = BOX[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.045",
                                fc=face, ec=edge, lw=lw, ls=ls, zorder=1))


def band(ax, x, y, w, kind, h=0.085):
    """Lower band inside a box marking a secondary activity of that stage."""
    face, edge, ls = BOX[kind]
    ax.add_patch(Rectangle((x + 0.05, y + 0.045), w - 0.10, h, fc=face, ec=edge, lw=0.7, ls=ls, zorder=2))


def box(ax, x, y, w, h, title, sub=None, kind="det", second=None, title_size=FS_LAB, sub_size=FS):
    """Diagram stage. `second` adds a band for a secondary category within the stage."""
    frame(ax, x, y, w, h, kind)
    lift = 0.05 if second else 0.0
    cx = x + w / 2
    if sub:
        ax.text(cx, y + lift + (h - lift) * 0.68, title, ha="center", va="center", fontsize=title_size,
                weight="bold", color=INK, zorder=3)
        ax.text(cx, y + lift + (h - lift) * 0.30, sub, ha="center", va="center", fontsize=sub_size,
                color=INK2, zorder=3, linespacing=1.1)
    else:
        ax.text(cx, y + lift + (h - lift) / 2, title, ha="center", va="center", fontsize=title_size,
                weight="bold", color=INK, linespacing=1.1, zorder=3)
    if second:
        band(ax, x, y, w, second)


def arrow(ax, p, q, ls="-", color=INK2, rad=0.0, lw=0.9, style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=9, color=color, lw=lw,
                                 ls=ls, shrinkA=1, shrinkB=1, connectionstyle=f"arc3,rad={rad}",
                                 zorder=4))


def elbow(ax, points, ls="-", color=INK2, lw=0.9):
    """Orthogonal connector through the given points, arrowhead on the last segment."""
    xs, ys = zip(*points[:-1])
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle="butt", zorder=4)
    arrow(ax, points[-2], points[-1], ls=ls, color=color, lw=lw)


def label(ax, x, y, text, size=FS, color=INK2, ha="center", va="center", style="italic", weight="normal"):
    return ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color, style=style, weight=weight, zorder=5)


def category_legend(ax, y, width, size=FS):
    """The shared four-category legend, centred horizontally at height y (inches)."""
    sw, sh, pad, gap = 0.24, 0.13, 0.07, 0.22
    fig = ax.figure
    fig.canvas.draw()
    inv = ax.transData.inverted()
    widths = []
    for _, text in CATEGORY_LABELS:
        t = ax.text(0, 0, text, fontsize=size)
        bb = t.get_window_extent().transformed(inv)
        widths.append(bb.x1 - bb.x0)
        t.remove()
    total = sum(sw + pad + w for w in widths) + gap * (len(widths) - 1)
    x = (width - total) / 2
    for (kind, text), w in zip(CATEGORY_LABELS, widths):
        face, edge, ls = BOX[kind]
        ax.add_patch(FancyBboxPatch((x, y - sh / 2), sw, sh, boxstyle="round,pad=0,rounding_size=0.02",
                                    fc=face, ec=edge, lw=0.9, ls=ls))
        ax.text(x + sw + pad, y, text, ha="left", va="center", fontsize=size, color=INK)
        x += sw + pad + w + gap
