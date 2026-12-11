"""Figures Fig1-Fig8 of the Digital Finance manuscript, drawn at printed size.

Run from the repository root (the frozen dataset and recorded results must exist;
no network access is used):

    python paper/digital_finance/figure_sources/make_df_figures.py

Writes paper/digital_finance/figures/Fig{1..8}.{pdf,eps,png}.

Data sources, all local:
  * the frozen price dataset, through src.data_loader / src.pipeline (Figs 2-4, 6, 7);
  * paper/draft/results/portfolio_results.json, the recorded portfolio results that
    every walk-forward curve and bootstrap draw is checked against before drawing;
  * paper/results/covariance_study.json and forecast/results/results.json (Fig 8);
  * agent.profiles.select_profiles and agent.allocation.allocate_amount for the
    profile and the 10,000 USD allocation shown in Fig 2.
Every value drawn is computed from these sources by the unchanged project
functions; nothing is typed in by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DF = HERE.parent
REPO = DF.parents[1]
DRAFT = REPO / "paper" / "draft"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "paper" / "experiments"))
sys.path.insert(0, str(REPO))

import common  # noqa: E402,F401  (puts the repository on sys.path for the experiment modules)
import dfstyle as fs  # noqa: E402
from dfstyle import (FS, FS_LAB, INK, INK2, MUTED, OKABE, TEXTWIDTH, WARN_TEXT, arrow, box,  # noqa: E402
                     canvas, category_legend, elbow, frame, label, panel_label)

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import TwoSlopeNorm, to_rgb  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Polygon, Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullFormatter  # noqa: E402

FIG = DF / "figures"
RES = DRAFT / "results"
W = TEXTWIDTH

# Strategy identity is fixed across every data figure: colour + line style + marker.
STRATEGY = {
    "EW": ("Equal weight", OKABE["black"], (0, (6, 2)), None),
    "GMV": ("GMV", OKABE["blue"], "-", "s"),
    "MaxSharpe": ("Maximum Sharpe", OKABE["vermillion"], "-", "o"),
    "Medium": ("Medium profile", OKABE["sky"], (0, (1.2, 1.2)), None),
    "High": ("High profile", OKABE["orange"], (0, (7, 2, 1.5, 2)), "^"),
}
WF_KEYS = {"EW": "EW", "GMV": "GMV|sample", "MaxSharpe": "MaxSharpe|sample",
           "Medium": "Medium|sample", "High": "High|sample"}


def analysis():
    from agent.profiles import select_profiles
    from src.pipeline import run_mpt_analysis

    result = run_mpt_analysis()
    payload = result.to_dict()
    return result, payload, select_profiles(payload)


# ============================================================== Fig 1 (concept)
def fig1():
    H = 2.62
    fig, ax = canvas(W, H)
    category_legend(ax, H - 0.12, W)
    bw, bh = 1.54, 0.74
    xs = (0.04, 1.78, 3.52)
    top, bot = 1.48, 0.42
    stages = [
        ("1  Historical data", r"$P_{i,t}\rightarrow R_{i,t}$, fixed dataset", "det", None),
        ("2  Portfolio optimisation", r"$\hat{\boldsymbol{\mu}},\hat{\boldsymbol{\Sigma}}\rightarrow$ GMV, MS, $\{\mathbf{w}_k\}$",
         "det", "check"),
        ("3  Selection, allocation", r"$k_{\mathrm{low}},k_{\mathrm{med}},k_{\mathrm{high}}$;  $A_i=Mw_i$", "det", "check"),
        ("4  Grounded explanation", r"LLM selects $I\subseteq\mathcal{F}$", "llm", "det"),
        ("5  Verification", "IDs, numbers, re-render", "check", None),
        ("6  Decision support", "verified allocation, text", "out", None),
    ]
    for i, (t, s, k, second) in enumerate(stages):
        x, y = xs[i % 3], top if i < 3 else bot
        box(ax, x, y, bw, bh, t, s, k, second=second)
    for row_y in (top, bot):
        for a, b in ((0, 1), (1, 2)):
            arrow(ax, (xs[a] + bw, row_y + bh / 2), (xs[b], row_y + bh / 2))
    # 3 -> 4: down the right side, back along a channel, into box 4.
    ch = (top + bot + bh) / 2
    elbow(ax, [(xs[2] + bw / 2, top), (xs[2] + bw / 2, ch), (xs[0] + bw / 2, ch), (xs[0] + bw / 2, bot + bh)])
    label(ax, (xs[1] + xs[2] + bw) / 2 - 0.2, ch + 0.085, r"verified result $\mathcal{R}$, read-only")
    # 5 -> 4 rejection path below row 2.
    arrow(ax, (xs[1] + 0.35, bot), (xs[0] + bw - 0.35, bot), ls=(0, (3, 2)), color=OKABE["vermillion"], rad=-0.55)
    label(ax, xs[1] - 0.12, 0.11, "reject: discard prose or use fallback plan", color=WARN_TEXT)
    fs.save(fig, FIG, "Fig1")


# ============================================================== Fig 2 (architecture)
def inset(fig, H, x, y, w, h):
    a = fig.add_axes([x / W, y / H, w / W, h / H])
    a.set_facecolor("white")
    a.grid(False)
    for s in a.spines.values():
        s.set_linewidth(0.5)
        s.set_color(INK2)
    a.tick_params(length=1.5, width=0.5, pad=1)
    return a


def fig2():
    from agent.allocation import allocate_amount
    from src.data_loader import load_stock_prices

    prices = load_stock_prices()
    assert prices.shape == (1255, 10), prices.shape
    result, payload, profiles = analysis()
    tickers = list(result.annual_expected_returns.index)
    assert list(prices.columns) == tickers
    frontier = payload["efficient_frontier"]
    fv = np.array([p["volatility"] for p in frontier]) * 100
    fr = np.array([p["expected_return"] for p in frontier]) * 100
    gmv = payload["portfolios"]["global_minimum_variance"]
    ms = payload["portfolios"]["maximum_sharpe"]
    med = profiles["medium"].to_dict()
    alloc = allocate_amount("10000", "USD", payload, "medium").to_dict()
    amounts = {t: float(v) for t, v in alloc["display"]["amounts"].items()}
    assert abs(sum(amounts.values()) - 10000.0) < 1e-9

    H = 3.62
    fig, ax = canvas(W, H)
    category_legend(ax, H - 0.12, W)

    # ---------------- row 1: deterministic computation path
    y1, h1, hm = 1.98, 1.30, 0.66
    ym = y1 + (h1 - hm) / 2
    X = {"data": (0.04, 1.22), "est": (1.35, 0.68), "opt": (2.12, 0.86), "sel": (3.07, 0.74), "res": (3.90, 1.16)}
    # Dataset: the actual adjusted prices, rebased to 1 on 4 January 2021 (log scale).
    x0, w0 = X["data"]
    frame(ax, x0, y1, w0, h1, "det")
    label(ax, x0 + w0 / 2, y1 + h1 - 0.12, "Dataset", size=FS_LAB, style="normal", weight="bold", color=INK)
    a = inset(fig, H, x0 + 0.1, y1 + 0.36, w0 - 0.2, 0.68)
    reb = prices / prices.iloc[0]
    greys = ["#1a1a1a", "#3d3d3d", "#5c5c5c", "#7a7a7a", "#2b2b2b", "#4d4d4d", "#6b6b6b", "#8a8a8a", "#333333", "#555555"]
    for j, t in enumerate(tickers):
        a.plot(reb.index, reb[t].to_numpy(), lw=0.45, color=greys[j])
    a.set_yscale("log")
    a.set_yticks([])
    a.yaxis.set_minor_locator(plt.NullLocator())
    a.set_xticks([reb.index[0], reb.index[-1]], ["2021", "2025"], fontsize=FS)
    a.get_xticklabels()[0].set_ha("left")
    a.get_xticklabels()[1].set_ha("right")
    a.set_xlim(reb.index[0], reb.index[-1])
    a.text(0.04, 0.95, r"$P_{i,t}/P_{i,1}$", transform=a.transAxes, ha="left", va="top", fontsize=FS, color=INK)
    label(ax, x0 + w0 / 2, y1 + 0.1, f"{prices.shape[1]} stocks × {prices.shape[0]:,} days", style="normal")

    box(ax, *X["est"][:1], ym, X["est"][1], hm, "Estimation", r"$\hat{\boldsymbol{\mu}},\ \hat{\boldsymbol{\Sigma}}$", "det")
    box(ax, X["opt"][0], ym, X["opt"][1], hm, "Optimisation", r"GMV, MS, $\{\mathbf{w}_k\}$", "det", second="check")
    box(ax, X["sel"][0], ym, X["sel"][1], hm, "Selection", r"profiles, $A_i$", "det", second="check")

    # Result R: mini frontier and the medium profile's weights, both from the result itself.
    x0, w0 = X["res"]
    frame(ax, x0, y1, w0, h1, "det")
    label(ax, x0 + w0 / 2, y1 + h1 - 0.12, r"Result $\mathcal{R}$", size=FS_LAB, style="normal", weight="bold",
          color=INK)
    a = inset(fig, H, x0 + 0.09, y1 + 0.40, 0.46, 0.62)
    a.plot(fv, fr, color=OKABE["blue"], lw=1.0)
    a.plot(gmv["volatility"] * 100, gmv["expected_return"] * 100, "s", ms=3.2, color=OKABE["blue"])
    a.plot(ms["volatility"] * 100, ms["expected_return"] * 100, "*", ms=5.5, color=OKABE["vermillion"], mec="white",
           mew=0.3)
    a.set_xticks([])
    a.set_yticks([])
    a.set_xlim(fv[0] - 4, fv[-1] + 3)
    a.set_ylim(fr[0] - 6, fr[-1] + 6)
    b = inset(fig, H, x0 + 0.64, y1 + 0.40, 0.43, 0.62)
    wv = np.array([med["weights"][t] for t in tickers]) * 100
    b.bar(np.arange(len(tickers)), wv, width=0.75, color=OKABE["sky"], edgecolor=INK2, lw=0.3)
    b.set_xticks([])
    b.set_yticks([])
    b.set_ylim(0, 40)
    b.set_xlim(-0.7, len(tickers) - 0.3)
    label(ax, x0 + 0.32, y1 + 0.27, "frontier", style="normal")
    label(ax, x0 + 0.855, y1 + 0.27, r"$w_i$", style="normal")
    label(ax, x0 + w0 / 2, y1 + 0.1, "read-only")

    cy = ym + hm / 2
    order = ["data", "est", "opt", "sel", "res"]
    for p, q in zip(order[:-1], order[1:]):
        arrow(ax, (X[p][0] + X[p][1], cy), (X[q][0], cy))

    # ---------------- row 2: grounded explanation path
    y2, h2, hn = 0.36, 1.26, 0.72
    yn = y2 + (h2 - hn) / 2
    Z = {"facts": (0.04, 0.80), "llm": (0.96, 0.80), "val": (1.88, 1.12), "ren": (3.12, 0.80), "out": (4.04, 1.02)}
    box(ax, Z["facts"][0], yn, Z["facts"][1], hn, "Facts", r"$\mathcal{F}(\mathcal{R})$", "det")
    box(ax, Z["llm"][0], yn, Z["llm"][1], hn, "LLM", r"IDs $I$, prose $a$", "llm")
    box(ax, Z["val"][0], yn, Z["val"][1], hn, "Validator", r"$\mathrm{num}(a)\subseteq\mathrm{num}(\mathcal{F}_I)$",
        "check")
    box(ax, Z["ren"][0], yn, Z["ren"][1], hn, "Renderer", "facts,\nprovenance", "det", second="check")
    # Output: a document-style rendering with the real 10,000 USD medium-profile allocation and metrics.
    x0, w0 = Z["out"]
    frame(ax, x0, y2, w0, h2, "out")
    label(ax, x0 + w0 / 2, y2 + h2 - 0.12, "Output", size=FS_LAB, style="normal", weight="bold", color=INK)
    px, py, pw, ph, fold = x0 + 0.09, y2 + 0.07, w0 - 0.18, h2 - 0.30, 0.10
    ax.add_patch(Polygon([(px, py), (px + pw, py), (px + pw, py + ph - fold), (px + pw - fold, py + ph), (px, py + ph)],
                         closed=True, fc="white", ec=INK2, lw=0.7, zorder=2))
    ax.add_patch(Polygon([(px + pw - fold, py + ph), (px + pw - fold, py + ph - fold), (px + pw, py + ph - fold)],
                         closed=True, fc="#E6E6E6", ec=INK2, lw=0.6, zorder=3))
    tx = px + 0.06
    label(ax, tx, py + ph - 0.1, "10,000 USD", ha="left", style="normal", color=INK)
    held = [t for t in ("XOM", "NVDA", "JNJ", "JPM", "GOOGL") if amounts[t] > 0]
    assert abs(sum(amounts[t] for t in held) - 10000.0) < 1e-9
    seg = [("#4D4D4D", ""), ("#FFFFFF", "////"), ("#A6A6A6", ""), ("#FFFFFF", "...."), ("#D9D9D9", "")]
    bx0, bwid, by, bh_ = tx, pw - 0.12, py + ph - 0.29, 0.1
    cur = bx0
    for t, (c, h) in zip(held, seg):
        wseg = bwid * amounts[t] / 10000.0
        ax.add_patch(Rectangle((cur, by), wseg, bh_, fc=c, ec=INK2, lw=0.4, hatch=h, zorder=4))
        cur += wseg
    label(ax, tx, py + ph - 0.40, rf"$\mu_p$ {med['expected_return'] * 100:.2f}%", ha="left", style="normal", color=INK)
    label(ax, tx, py + ph - 0.54, rf"$\sigma_p$ {med['volatility'] * 100:.2f}%", ha="left", style="normal", color=INK)
    for k, frac in enumerate((0.95, 0.7)):
        ax.add_patch(Rectangle((tx, py + ph - 0.66 - 0.075 * k), bwid * frac, 0.035, fc="#BFBFBF", ec="none", zorder=4))
    # provenance / verification indicator: a drawn check mark in a grey (verification) tag
    cx0, cy0 = tx, py + 0.05
    ax.add_patch(Rectangle((cx0, cy0), 0.11, 0.11, fc=fs.BOX["check"][0], ec=INK2, lw=0.5, zorder=4))
    ax.plot([cx0 + 0.022, cx0 + 0.047, cx0 + 0.09], [cy0 + 0.058, cy0 + 0.028, cy0 + 0.088], color=INK, lw=1.0,
            solid_capstyle="round", zorder=5)
    label(ax, cx0 + 0.15, cy0 + 0.055, "provenance", ha="left", style="normal", color=INK)

    cy = yn + hn / 2
    order = ["facts", "llm", "val", "ren", "out"]
    for p, q in zip(order[:-1], order[1:]):
        arrow(ax, (Z[p][0] + Z[p][1], cy), (Z[q][0], cy))

    # read-only hand-over from R to the fact catalogue
    ch = 1.73
    rx = X["res"][0] + X["res"][1] / 2
    fx = Z["facts"][0] + Z["facts"][1] / 2
    elbow(ax, [(rx, y1), (rx, ch), (fx, ch), (fx, yn + hn)])
    label(ax, 2.3, ch + 0.11, r"$\mathcal{R}$ passed read-only: nothing below can change a weight, return or constraint")
    # invalid plan -> deterministic fallback plan to the renderer
    vx = Z["val"][0] + Z["val"][1] / 2
    rnx = Z["ren"][0] + Z["ren"][1] / 2
    yb = 0.2
    elbow(ax, [(vx, yn), (vx, yb), (rnx, yb), (rnx, yn)], ls=(0, (3, 2)), color=OKABE["vermillion"])
    label(ax, (vx + rnx) / 2, yb + 0.1, "invalid: fallback plan", color=WARN_TEXT)
    fs.save(fig, FIG, "Fig2")


# ============================================================== Fig 3 (covariance heatmap)
def contrast_text(rgb):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    def lum(c):
        return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])

    L = lum(rgb)
    c_white = 1.05 / (L + 0.05)
    c_black = (L + 0.05) / (lum(to_rgb(INK)) + 0.05)
    return ("white", c_white) if c_white >= c_black else (INK, c_black)


def fig3():
    result, _, _ = analysis()
    cov = result.annual_covariance
    tickers = list(cov.index)
    assert tickers == list(result.annual_expected_returns.index), "ticker order must match the dataset"
    m = cov.to_numpy()
    assert np.allclose(m, m.T), "covariance must be symmetric"
    v = m * 100.0  # units of 10^-2
    vmax = float(np.abs(v).max())
    side = 3.5
    fh = 4.62
    fig = plt.figure(figsize=(W, fh))
    left = (W - side) / 2 + 0.18
    ax = fig.add_axes([left / W, 0.5 / fh, side / W, side / fh])
    cax = fig.add_axes([left / W, (0.5 + side + 0.16) / fh, side / W, 0.1 / fh])
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    cmap = plt.get_cmap("RdBu_r")
    im = ax.imshow(v, cmap=cmap, norm=norm)
    n = len(tickers)
    worst = 99.0
    for i in range(n):
        for j in range(n):
            val = v[i, j]
            colour, ratio = contrast_text(cmap(norm(val))[:3])
            worst = min(worst, ratio)
            ax.text(j, i, f"{val:.2f}".replace("-", "−"), ha="center", va="center", fontsize=FS, color=colour,
                    weight="bold" if i == j else "normal")
        ax.add_patch(Rectangle((i - 0.5, i - 0.5), 1, 1, fill=False, ec=INK, lw=1.0))
    print(f"  heatmap: minimum text contrast {worst:.1f}:1")
    ax.set_xticks(range(n), tickers, rotation=45, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(n), tickers)
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cax.xaxis.set_ticks_position("top")
    cax.xaxis.set_label_position("top")
    cb.set_label(r"Annualised covariance $\hat{\Sigma}_{ij}$ ($\times 10^{-2}$)", fontsize=FS_LAB)
    cb.ax.tick_params(labelsize=FS, length=2)
    cb.outline.set_linewidth(0.5)
    fs.save(fig, FIG, "Fig3")


# ============================================================== Fig 4 (frontier)
def fig4(pr):
    result, payload, profiles = analysis()
    tickers = list(result.annual_expected_returns.index)
    mu = result.annual_expected_returns.to_numpy()
    cov = result.annual_covariance.to_numpy()
    frontier = payload["efficient_frontier"]
    fv = np.array([p["volatility"] for p in frontier]) * 100
    fr = np.array([p["expected_return"] for p in frontier]) * 100
    Wt = np.array([[p["weights"][t] for t in tickers] for p in frontier])
    ins = pr["in_sample"]
    assert abs(ins["GMV"]["volatility"] * 100 - fv[0]) < 1e-9, "frontier does not match recorded results"

    fig, (ax, bx) = plt.subplots(2, 1, figsize=(W, 6.25), height_ratios=[1.2, 1], layout="constrained")
    fig.get_layout_engine().set(h_pad=0.06, hspace=0.04)
    ax.plot(fv, fr, color=OKABE["blue"], lw=1.6, label=f"Efficient frontier ({len(frontier)} points)", zorder=2)
    ax.scatter(fv, fr, s=5, color=OKABE["blue"], zorder=3)
    av = np.sqrt(np.diag(cov)) * 100
    ax.scatter(av, mu * 100, s=22, facecolor="white", edgecolor=INK2, lw=0.9, zorder=3, label="Individual stocks")
    offsets = {"NVDA": (5, -4, "left"), "PG": (5, -3, "left"), "JNJ": (5, -3, "left"), "XOM": (-5, 3, "right"),
               "GOOGL": (5, 1, "left"), "META": (5, -3, "left"), "JPM": (5, 2, "left"), "AMZN": (5, -3, "left"),
               "MSFT": (-5, -8, "right"), "AAPL": (5, -7, "left")}
    for t, x, y in zip(tickers, av, mu * 100):
        dx, dy, ha = offsets[t]
        ax.annotate(t, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=FS, color=INK2, ha=ha)
    ms, gm, ew = ins["Maximum Sharpe"], ins["GMV"], ins["Equal weight"]
    xs = np.linspace(0, 42, 50)
    ax.plot(xs, 4 + ms["sharpe"] * xs, color=MUTED, lw=0.9, ls=(0, (4, 2)), zorder=1,
            label=r"Capital allocation line")
    ax.scatter(gm["volatility"] * 100, gm["expected_return"] * 100, marker="s", s=48, color=OKABE["blue"],
               edgecolor="white", lw=0.9, zorder=6, label=f"GMV ({gm['sharpe']:.2f})")
    ax.scatter(ms["volatility"] * 100, ms["expected_return"] * 100, marker="*", s=130, color=OKABE["vermillion"],
               edgecolor="white", lw=0.7, zorder=7, label=f"Max. Sharpe ({ms['sharpe']:.2f})")
    ax.scatter(ew["volatility"] * 100, ew["expected_return"] * 100, marker="D", s=32, color=OKABE["black"],
               edgecolor="white", lw=0.7, zorder=6, label=f"Equal weight ({ew['sharpe']:.2f})")
    for name, dxy in (("low", (-8, -10)), ("medium", (-10, 6)), ("high", (8, -12))):
        p = ins[f"Profile: {name}"]
        ax.scatter(p["volatility"] * 100, p["expected_return"] * 100, s=105, facecolor="none",
                   edgecolor=INK, lw=1.1, zorder=8, label="Risk profiles" if name == "low" else None)
        ax.annotate(name, (p["volatility"] * 100, p["expected_return"] * 100), xytext=dxy,
                    textcoords="offset points", fontsize=FS, color=INK, ha="left" if dxy[0] > 0 else "right")
    ax.set_xlabel(r"Annualised volatility $\sigma_p$ (%)")
    ax.set_ylabel(r"Historical expected return $\mu_p$ (%)")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 85)
    h, l = ax.get_legend_handles_labels()
    order = [0, 2, 3, 4, 5, 6, 1]
    ax.legend([h[i] for i in order], [l[i] for i in order], loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=3,
              handlelength=1.8, columnspacing=1.0, borderaxespad=0.0, handletextpad=0.5)
    panel_label(ax, "(a)", x=-0.075, y=1.0)

    named = ["JNJ", "PG", "MSFT", "XOM", "NVDA", "JPM", "GOOGL"]
    other = [t for t in tickers if t not in named]
    cols = [OKABE["green"], OKABE["yellow"], OKABE["purple"], OKABE["vermillion"], OKABE["blue"],
            OKABE["sky"], OKABE["orange"], "#BDBDBD"]
    hatches = ["", "..", "", "//", "", "\\\\", "xx", ""]
    stacks = [Wt[:, tickers.index(t)] * 100 for t in named] + [Wt[:, [tickers.index(t) for t in other]].sum(axis=1) * 100]
    labels = named + ["Other (" + ", ".join(other) + ")"]
    polys = bx.stackplot(fv, *stacks, colors=cols, edgecolor="white", linewidth=0.5)
    for poly, hh in zip(polys, hatches):
        poly.set_hatch(hh)
        poly.set_edgecolor("white")
    for name in ("low", "medium", "high"):
        idx = profiles[name].selection["frontier_index"]
        bx.axvline(fv[idx], color=INK, lw=0.8, ls=(0, (3, 2)))
        bx.text(fv[idx] + 0.4, 3, name, fontsize=FS, color=INK, ha="left", va="bottom",
                bbox={"fc": "white", "ec": "none", "pad": 0.8})
    cum = np.cumsum(np.vstack(stacks), axis=0)
    for j, lab in enumerate(labels[:-1]):
        lower = cum[j - 1] if j else np.zeros_like(cum[0])
        thick = cum[j] - lower
        i = 6 + int(np.argmax(thick[6:-6]))
        if thick[i] > 11:
            bx.text(fv[i], lower[i] + thick[i] / 2, lab, fontsize=FS, color=INK, ha="center", va="center",
                    bbox={"fc": "white", "ec": "none", "pad": 0.6})
    bx.set_xlim(fv[0], fv[-1])
    bx.set_ylim(0, 100)
    bx.set_xlabel(r"Frontier volatility $\sigma_k$ (%)")
    bx.set_ylabel(r"Weight $w_{k,i}$ (%)")
    bx.grid(False)
    bx.legend(handles=[Patch(facecolor=c, hatch=hh, edgecolor="white", label=lb) for c, hh, lb in zip(cols, hatches, labels)],
              loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=4, handlelength=1.4, columnspacing=1.0,
              borderaxespad=0.0, handletextpad=0.5)
    panel_label(bx, "(b)", x=-0.075, y=1.0)
    fs.save(fig, FIG, "Fig4")


# ============================================================== Fig 5 (workflows)
def fig5():
    H = 4.05
    fig, ax = canvas(W, H)
    category_legend(ax, H - 0.12, W)
    bw, bh, gap = 0.89, 0.66, 0.14
    xs = [0.04 + i * (bw + gap) for i in range(5)]
    label(ax, 0.04, 3.62, "(a) Quick explanation", ha="left", style="normal", weight="bold", size=FS_LAB, color=INK)
    ya = 2.82
    row = [("Facts", r"catalogue $\mathcal{F}$", "det", None),
           ("Look-up", r"$\leq 4$ tool calls", "llm", "det"),
           ("Plan", r"$(s,\ I,\ a)$", "llm", None),
           ("Validate", "IDs, numbers", "check", None),
           ("Render", "cited facts", "det", "check")]
    for i, (t, s, k, second) in enumerate(row):
        box(ax, xs[i], ya, bw, bh, t, s, k, second=second)
    for i in range(4):
        arrow(ax, (xs[i] + bw, ya + bh / 2), (xs[i + 1], ya + bh / 2))
    yo, oh, ow = 1.92, 0.48, 0.9
    outs = [(2, "Fallback", "error or\ninvalid plan", OKABE["vermillion"], WARN_TEXT, (0, (3, 2))),
            (3, "Prose dropped,\nfacts shown", "number\ncheck fails", INK2, INK2, "-"),
            (4, "Answered", "passes", INK2, INK2, "-")]
    for i, t, why, color, tcolor, ls in outs:
        cx = xs[i] + bw / 2
        box(ax, cx - ow / 2, yo, ow, oh, t, None, "out", title_size=FS)
        arrow(ax, (cx, ya), (cx, yo + oh), ls=ls, color=color)
        label(ax, cx + 0.06, (ya + yo + oh) / 2, why, color=tcolor, ha="left")
    ax.plot([0.04, W - 0.04], [1.70, 1.70], color=fs.GRID, lw=0.8)
    label(ax, 0.04, 1.54, "(b) Portfolio review", ha="left", style="normal", weight="bold", size=FS_LAB, color=INK)
    yb = 0.55
    box(ax, xs[0], yb, bw, bh, "Select", "candidates", "det")
    box(ax, xs[1], yb + 0.39, bw, 0.5, "Risk", None, "det", title_size=FS)
    box(ax, xs[1], yb - 0.23, bw, 0.5, "News (opt.)", None, "det", second="llm", title_size=FS)
    box(ax, xs[2], yb, bw, bh, "Synthesis", "block plan", "llm", second="det")
    box(ax, xs[3], yb, bw, bh, "Validator", "re-selection", "check")
    box(ax, xs[4], yb, bw, bh, "Response", "per section", "out")
    arrow(ax, (xs[0] + bw, yb + bh / 2 + 0.1), (xs[1], yb + 0.64))
    arrow(ax, (xs[0] + bw, yb + bh / 2 - 0.1), (xs[1], yb + 0.02))
    arrow(ax, (xs[1] + bw, yb + 0.64), (xs[2], yb + bh / 2 + 0.1))
    arrow(ax, (xs[1] + bw, yb + 0.02), (xs[2], yb + bh / 2 - 0.1))
    for i in (2, 3):
        arrow(ax, (xs[i] + bw, yb + bh / 2), (xs[i + 1], yb + bh / 2))
    label(ax, xs[1] + bw / 2, 0.14, "parallel branches")
    label(ax, xs[3] + bw / 2 + 0.5, 0.14, r"candidates $=$ fresh selection")
    fs.save(fig, FIG, "Fig5")


# ============================================================== Figs 6 and 7
def fig6_fig7(pr):
    import portfolio_experiments as pe
    from src.data_loader import load_stock_prices
    from src.returns import calculate_daily_returns

    returns = calculate_daily_returns(load_stock_prices())
    tickers = list(returns.columns)
    res, index, *_ = pe.walk_forward(returns, 504)
    table = pr["walk_forward"]["504"]["table"]
    for k in WF_KEYS.values():
        cum = float(np.prod(1 + res[k]["gross"]) - 1)
        assert abs(cum - table[k]["cum_return"]) < 1e-9, f"walk-forward {k} does not match recorded results"

    fig, (aw, ad) = plt.subplots(2, 1, figsize=(W, 4.75), sharex=True, height_ratios=[1.6, 1], layout="constrained")
    ends = {}
    for key, (lab, color, ls, mk) in STRATEGY.items():
        r = res[WF_KEYS[key]]["gross"]
        wealth = np.cumprod(1 + r)
        dd = wealth / np.maximum.accumulate(wealth) - 1
        kw = dict(color=color, ls=ls, lw=1.25, marker=mk, markevery=60, ms=4)
        aw.plot(index, wealth, label=lab, **kw)
        ad.plot(index, dd * 100, **kw)
        ends[key] = wealth[-1]
    order = sorted(ends, key=lambda k: ends[k])
    pos, last = {}, -np.inf
    for k in order:
        pos[k] = last = max(np.log10(ends[k]), last + 0.06)
    for k in order:
        aw.annotate(f"{STRATEGY[k][0]} {table[WF_KEYS[k]]['sharpe']:.2f}", (index[-1], ends[k]),
                    xytext=(index[-1] + np.timedelta64(15, "D"), 10 ** pos[k]), textcoords="data",
                    fontsize=FS, color=INK, va="center")
    aw.set_yscale("log")
    aw.set_yticks([1, 1.5, 2, 3, 4, 6])
    aw.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    aw.yaxis.set_minor_formatter(NullFormatter())
    aw.set_ylabel("Growth of 1 (log scale)")
    aw.set_xlim(index[0], index[-1] + np.timedelta64(400, "D"))
    aw.legend(loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=3, handlelength=2.6, columnspacing=1.2,
              borderaxespad=0.0, handletextpad=0.4)
    panel_label(aw, "(a)", x=-0.085)
    ad.set_ylabel("Drawdown (%)")
    ad.set_ylim(-35, 2)
    years = [np.datetime64("2024-01-01"), np.datetime64("2025-01-01")]
    ad.set_xticks([index[0]] + years + [index[-1]], ["Jan 2023", "2024", "2025", "Dec 2025"])
    panel_label(ad, "(b)", x=-0.085)
    fs.save(fig, FIG, "Fig6")

    boot = pe.bootstrap_weights(returns, pe.BOOTSTRAP_DRAWS)
    for name in ("GMV", "MaxSharpe"):
        rec = np.array([pr["bootstrap"][name]["mean"][t] for t in tickers])
        assert np.allclose(boot[name].mean(axis=0), rec, atol=1e-12), f"bootstrap {name} does not match"
    fig, ax = plt.subplots(figsize=(W, 2.95), layout="constrained")
    posn = np.arange(len(tickers))
    styles = (("GMV", OKABE["blue"], OKABE["blue"], "", -0.19),
              ("MaxSharpe", "white", OKABE["vermillion"], "////", 0.19))
    for name, face, edge, hatch, shift in styles:
        Wb = boot[name] * 100
        # whis=1.5 (matplotlib default, stated explicitly): whiskers reach the most extreme draw
        # within 1.5 IQR of the quartiles; draws beyond them are not drawn (showfliers=False).
        bp = ax.boxplot([Wb[:, i] for i in range(len(tickers))], positions=posn + shift, widths=0.32,
                        whis=1.5, patch_artist=True, showfliers=False,
                        medianprops={"color": "white" if face != "white" else edge, "lw": 1.3},
                        whiskerprops={"color": edge, "lw": 0.9}, capprops={"color": edge, "lw": 0.9})
        for b in bp["boxes"]:
            b.set_facecolor(face)
            b.set_edgecolor(edge)
            b.set_hatch(hatch)
    ax.set_xticks(posn, tickers)
    ax.set_ylabel(r"Weight $w_i^{(b)}$ (%)")
    ax.grid(axis="x", visible=False)
    l1g = pr["bootstrap"]["GMV"]["mean_l1_from_full_sample"]
    l1m = pr["bootstrap"]["MaxSharpe"]["mean_l1_from_full_sample"]
    ax.legend(handles=[Patch(facecolor=OKABE["blue"], edgecolor=OKABE["blue"], label=f"GMV (mean $L_1$ distance {l1g:.2f})"),
                       Patch(facecolor="white", edgecolor=OKABE["vermillion"], hatch="////",
                             label=f"Maximum Sharpe (mean $L_1$ distance {l1m:.2f})")],
              loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, borderaxespad=0.0, handlelength=1.6)
    fs.save(fig, FIG, "Fig7")


# ============================================================== Fig 8 (appendix sensitivity)
def fig8():
    cs = json.loads((REPO / "paper" / "results" / "covariance_study.json").read_text())
    fr = json.loads((REPO / "forecast" / "results" / "results.json").read_text())
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(W, 5.6), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.06, hspace=0.05)

    names = {"sample": "Sample (baseline)", "lw_identity": "LW, identity", "lw_cc": "LW, const. corr.",
             "ewma_0.94": r"EWMA $\lambda=0.94$", "ewma_0.97": r"EWMA $\lambda=0.97$",
             "blend_adaptive": "Adaptive blend", "average_1to4": "Average of four"}
    # Label positions in data coordinates (turnover %, volatility %), with a leader line to each point.
    spots = {"sample": (9.5, 12.9), "lw_cc": (9.5, 12.25), "lw_identity": (9.5, 10.3), "average_1to4": (13.0, 11.55),
             "blend_adaptive": (19.0, 10.05), "ewma_0.97": (22.0, 12.9), "ewma_0.94": (40.0, 12.3)}
    res = cs["settings"]["primary"]["results"]
    for k, lab in names.items():
        g = res[k]["gmv"]
        perf = g["performance"]["test"]
        vol = perf["ann_vol"] * 100
        lo, hi = (v * 100 for v in perf["ann_vol_ci95"])
        to = g["avg_turnover"] * 100
        base = k == "sample"
        ax.errorbar(to, vol, yerr=[[vol - lo], [hi - vol]], fmt="s" if base else "o", ms=5.5 if base else 4.5,
                    color=OKABE["blue"] if base else INK2, mfc=OKABE["blue"] if base else "white", lw=0.8, capsize=2.5)
        ax.annotate(lab, (to, vol), xytext=spots[k], textcoords="data", fontsize=FS, color=INK, ha="left",
                    va="center", zorder=5, bbox={"fc": "white", "ec": "none", "pad": 0.5},
                    arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.5, "shrinkA": 0, "shrinkB": 3})
    ax.set_xscale("log")
    ax.set_xticks([5, 10, 20, 50])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(4.5, 90)
    ax.set_xlabel("Mean one-way turnover per rebalance (%, log scale)")
    ax.set_ylabel("Realised GMV volatility (%)")
    ax.legend(handles=[Line2D([], [], marker="s", ls="none", ms=5.5, color=OKABE["blue"], label="Sample covariance (baseline)"),
                       Line2D([], [], marker="o", ls="none", ms=4.5, mfc="white", mec=INK2, label="Alternative estimator"),
                       Line2D([], [], marker="|", ls="none", ms=9, mew=0.9, color=INK2, label="95% bootstrap interval")],
              loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, borderaxespad=0.0, handletextpad=0.3,
              columnspacing=1.2)
    panel_label(ax, "(a)", x=-0.085)

    pm, tab = fr["prediction_metrics"], fr["portfolio"]["table"]
    lab = {"hist_mean": "Historical mean (baseline)", "momentum_12m": "Momentum 12m", "ridge": "Ridge",
           "gbt": "Gradient-boosted trees", "blend_ridge": "Ridge + hist. blend", "blend_gbt": "GBT + hist. blend",
           "bayes_stein": "Bayes–Stein", "xs_ridge": "Cross-sectional Ridge", "combo": "BS + XS Ridge"}
    off = {"gbt": (0, 7, "left"), "momentum_12m": (5, -11, "left"), "ridge": (5, 3, "left"),
           "blend_ridge": (6, -11, "left"), "blend_gbt": (5, 5, "left"), "hist_mean": (-6, -10, "right"),
           "bayes_stein": (5, 2, "left"), "xs_ridge": (-6, -2, "right"), "combo": (5, -3, "left")}
    for k, l in lab.items():
        x, y = pm[k]["r2_vs_hist_mean"], tab[f"MaxSharpe|{k}"]["sharpe"]
        base, r2 = k == "hist_mean", k in ("bayes_stein", "xs_ridge", "combo")
        bx.scatter(x, y, s=38 if base else 28, marker="s" if r2 else "o", zorder=3,
                   facecolor=OKABE["blue"] if base else (OKABE["vermillion"] if r2 else "white"),
                   edgecolor=OKABE["blue"] if base else (OKABE["vermillion"] if r2 else INK2), lw=0.9)
        bx.annotate(l, (x, y), xytext=off[k][:2], textcoords="offset points", fontsize=FS, color=INK, ha=off[k][2])
    ew = tab["EW"]["sharpe"]
    bx.axhline(ew, color=OKABE["black"], lw=0.9, ls=(0, (6, 2)))
    bx.text(-0.245, ew + 0.03, f"Equal weight {ew:.2f}", fontsize=FS, color=INK, va="bottom")
    bx.axvline(0, color=MUTED, lw=0.7)
    bx.set_xlabel(r"Forecast $R^2_{\mathrm{OOS}}$ relative to the historical mean")
    bx.set_ylabel("Sharpe ratio (max. Sharpe)")
    bx.set_xlim(-0.25, 0.07)
    bx.set_ylim(0.8, 2.08)
    bx.legend(handles=[Line2D([], [], marker="o", ls="none", ms=6, color=OKABE["blue"], label="Historical mean (baseline)"),
                       Line2D([], [], marker="o", ls="none", ms=5.3, mfc="white", mec=INK2, label="Round 1 forecast"),
                       Line2D([], [], marker="s", ls="none", ms=5.3, color=OKABE["vermillion"], label="Round 2 forecast"),
                       Line2D([], [], color=OKABE["black"], lw=0.9, ls=(0, (6, 2)), label="Equal weight")],
              loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, borderaxespad=0.0, handletextpad=0.3,
              columnspacing=1.2, handlelength=2.0)
    panel_label(bx, "(b)", x=-0.085)
    fs.save(fig, FIG, "Fig8")


if __name__ == "__main__":
    fs.apply()
    pr = json.loads((RES / "portfolio_results.json").read_text())
    only = set(sys.argv[1:])
    jobs = {"1": fig1, "2": fig2, "3": fig3, "4": lambda: fig4(pr), "5": fig5, "67": lambda: fig6_fig7(pr), "8": fig8}
    for key, job in jobs.items():
        if not only or key in only:
            job()
