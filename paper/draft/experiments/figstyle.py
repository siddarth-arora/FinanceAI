"""Shared figure style for the draft manuscript.

Every figure is drawn at its final printed size (TEXTWIDTH inches wide, the
A4 text block with 2.5 cm margins) and saved without bbox cropping, so LaTeX
includes it at natural size and the font sizes below are the printed sizes.
Colours are the Okabe-Ito colourblind-safe set; every series also carries a
line style, marker or hatch so the figures survive grayscale printing.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

TEXTWIDTH = 6.25  # inches; \textwidth is 6.30 in

OKABE = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
    "yellow": "#F0E442", "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7",
}
INK, INK2, MUTED, GRID = "#111111", "#404040", "#8C8C8C", "#E0E0E0"

# Diagram box styles: (face, edge, line style). Distinguishable in grayscale by
# fill lightness and edge style, not by hue alone.
BOX = {
    "det": ("#E3ECF5", "#1F4E79", "-"),       # deterministic Python computation
    "llm": ("#FFFFFF", "#D55E00", (0, (4, 2))),  # language-model step (dashed edge)
    "check": ("#D4D4D4", "#262626", "-"),     # deterministic verification
    "out": ("#FFFFFF", "#262626", "-"),       # output
}


def apply() -> None:
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 9.5,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "axes.edgecolor": INK2,
        "axes.labelcolor": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.8,
        "lines.linewidth": 1.5,
        "legend.frameon": False,
        "savefig.dpi": 300,
        "savefig.bbox": None,
        "pdf.fonttype": 42,
    })


def save(fig, out_dir: Path, name: str) -> None:
    fig.savefig(out_dir / f"{name}.pdf")
    fig.savefig(out_dir / f"{name}.png", dpi=300)
    plt.close(fig)
    print("saved", name, f"{fig.get_figwidth():.2f} x {fig.get_figheight():.2f} in")


# ----------------------------------------------------------------- diagrams
def canvas(width: float, height: float):
    """Axes in inch units, so layout coordinates match the printed page."""
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, title, sub=None, kind="det", title_size=10, sub_size=9):
    face, edge, ls = BOX[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.05",
                                fc=face, ec=edge, lw=1.1, ls=ls))
    cx = x + w / 2
    if sub:
        ax.text(cx, y + h * 0.66, title, ha="center", va="center", fontsize=title_size,
                weight="bold", color=INK)
        ax.text(cx, y + h * 0.28, sub, ha="center", va="center", fontsize=sub_size, color=INK2)
    else:
        ax.text(cx, y + h / 2, title, ha="center", va="center", fontsize=title_size,
                weight="bold", color=INK, linespacing=1.15)


def arrow(ax, p, q, ls="-", color=INK2, rad=0.0, lw=1.1, style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=11, color=color, lw=lw,
                                 ls=ls, shrinkA=1, shrinkB=1, connectionstyle=f"arc3,rad={rad}"))


def elbow(ax, points, ls="-", color=INK2, lw=1.1):
    """Orthogonal connector through the given points, arrowhead on the last segment."""
    xs, ys = zip(*points[:-1])
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle="butt")
    arrow(ax, points[-2], points[-1], ls=ls, color=color, lw=lw)


def label(ax, x, y, text, size=9, color=INK2, ha="center", va="center", style="italic", weight="normal"):
    ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color, style=style, weight=weight)


def legend_swatches(ax, x, y, items, size=9, gap=0.18):
    """Small swatch legend for diagram box styles: items = [(kind, text), ...]."""
    for kind, text in items:
        face, edge, ls = BOX[kind]
        ax.add_patch(FancyBboxPatch((x, y - 0.06), 0.22, 0.13, boxstyle="round,pad=0,rounding_size=0.02",
                                    fc=face, ec=edge, lw=1.0, ls=ls))
        t = ax.text(x + 0.29, y, text, ha="left", va="center", fontsize=size, color=INK)
        ax.figure.canvas.draw()
        bb = t.get_window_extent().transformed(ax.transData.inverted())
        x = bb.x1 + gap
