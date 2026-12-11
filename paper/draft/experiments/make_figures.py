"""Figures for the draft manuscript (paper/draft/figures/), drawn at printed size.

Run from the repository root after rerun_offline.py:

    python paper/draft/experiments/make_figures.py

Data figures read paper/draft/results/portfolio_results.json (this revision),
paper/results/covariance_study.json and forecast/results/results.json. The
walk-forward curves and bootstrap draws are recomputed with the unchanged
functions and seeds of paper/experiments/portfolio_experiments.py and checked
against the recorded results before anything is drawn. The covariance heatmap
has its own script, make_covariance_heatmap.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(REPO / "paper" / "experiments"))
sys.path.insert(0, str(REPO))

import common  # noqa: E402,F401  (puts the repository on sys.path for the experiment modules)
import figstyle as fs  # noqa: E402
from figstyle import INK, INK2, MUTED, OKABE, TEXTWIDTH, arrow, box, canvas, elbow, label  # noqa: E402

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullFormatter  # noqa: E402

FIG = DRAFT / "figures"
RES = DRAFT / "results"
FIG.mkdir(exist_ok=True)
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


# ============================================================== Figure 1
def figure1():
    fig, ax = canvas(W, 2.75)
    bw, bh = 1.95, 0.72
    xs = (0.05, 2.15, 4.25)
    top, bot = 1.62, 0.52
    stages = [
        ("1  Historical data", r"$P_{i,t}\rightarrow R_{i,t}$, fixed dataset", "det"),
        ("2  Portfolio optimisation", r"$\hat{\boldsymbol{\mu}},\hat{\boldsymbol{\Sigma}}\rightarrow$ GMV, MS, frontier", "det"),
        ("3  Selection, allocation", r"$k_{\mathrm{low}},k_{\mathrm{med}},k_{\mathrm{high}}$;  $A_i=Mw_i$", "det"),
        ("4  Grounded explanation", r"LLM selects fact IDs $I\subseteq\mathcal{F}$", "llm"),
        ("5  Verification", r"IDs, numbers, re-rendering", "check"),
        ("6  Decision support", r"verified allocation and text", "out"),
    ]
    for i, (t, s, k) in enumerate(stages):
        x, y = xs[i % 3], top if i < 3 else bot
        box(ax, x, y, bw, bh, t, s, k)
    for row_y in (top, bot):
        for a, b in ((0, 1), (1, 2)):
            arrow(ax, (xs[a] + bw, row_y + bh / 2), (xs[b], row_y + bh / 2))
    # 3 -> 4: down the right side, back along a channel, into box 4.
    ch = (top + bot + bh) / 2
    elbow(ax, [(xs[2] + bw / 2, top), (xs[2] + bw / 2, ch), (xs[0] + bw / 2, ch), (xs[0] + bw / 2, bot + bh)])
    label(ax, 3.12, ch + 0.09, r"verified result $\mathcal{R}$, read-only", size=9)
    # 5 -> 4 rejection path below row 2.
    arrow(ax, (xs[1] + 0.35, bot), (xs[0] + bw - 0.35, bot), ls=(0, (3, 2)), color=OKABE["vermillion"], rad=-0.55)
    label(ax, xs[1] - 0.08, 0.13, "reject: discard prose or use fallback plan", size=9, color=OKABE["vermillion"])
    fs.legend_swatches(ax, 0.05, 2.58, [("det", "deterministic computation"), ("llm", "language model"),
                                        ("check", "verification"), ("out", "output")])
    fs.save(fig, FIG, "fig1_concept")


# ============================================================== Figure 2
def figure2():
    fig, ax = canvas(W, 3.45)
    bw, bh, gap = 1.09, 0.70, 0.18
    xs = [0.05 + i * (bw + gap) for i in range(5)]
    y1, y2 = 2.25, 0.72
    label(ax, 0.05, y1 + bh + 0.2, "Deterministic computation (fixed dataset, no network access)",
          ha="left", style="normal", weight="bold", size=10, color=INK)
    label(ax, 0.78, y2 + bh + 0.2, "Grounded explanation (model output checked before display)",
          ha="left", style="normal", weight="bold", size=10, color=INK)
    row1 = [("Dataset", r"$P_{i,t}$", "det"), ("Estimation", r"$\hat{\boldsymbol{\mu}},\ \hat{\boldsymbol{\Sigma}}$", "det"),
            ("Optimisation", r"GMV, MS, $\{\mathbf{w}_k\}$", "det"), ("Selection", r"profiles, $A_i$", "det"),
            ("Result $\\mathcal{R}$", "verified", "check")]
    row2 = [("Facts", r"$\mathcal{F}(\mathcal{R})$", "det"), ("LLM", r"IDs $I$, prose $a$", "llm"),
            ("Validator", r"$\mathrm{num}(a)\subseteq\mathrm{num}(\mathcal{F}_I)$", "check"),
            ("Renderer", "facts, provenance", "det"), ("Output", "investor", "out")]
    for row, y in ((row1, y1), (row2, y2)):
        for i, (t, s, k) in enumerate(row):
            box(ax, xs[i], y, bw, bh, t, s, k, sub_size=8.8 if i == 2 and y == y2 else 9)
        for i in range(4):
            arrow(ax, (xs[i] + bw, y + bh / 2), (xs[i + 1], y + bh / 2))
    ch = 1.82
    elbow(ax, [(xs[4] + bw / 2, y1), (xs[4] + bw / 2, ch), (xs[0] + bw / 2, ch), (xs[0] + bw / 2, y2 + bh)])
    label(ax, 3.1, ch + 0.1, r"read-only: no component below may change a weight, return or constraint", size=9)
    # The model sees only the catalogue; the validator returns failures to a deterministic plan.
    elbow(ax, [(xs[2] + bw / 2, y2), (xs[2] + bw / 2, 0.38), (xs[3] + bw / 2, 0.38), (xs[3] + bw / 2, y2)],
          ls=(0, (3, 2)), color=OKABE["vermillion"])
    label(ax, (xs[2] + xs[3] + bw) / 2, 0.5, "invalid: fallback plan", size=9, color=OKABE["vermillion"])
    label(ax, xs[0], 0.2, r"$\mathrm{num}(\cdot)$: set of numeric tokens;  $\mathcal{F}_I$: facts cited by $I$",
          size=9, ha="left", style="normal")
    fs.save(fig, FIG, "fig2_architecture")


# ============================================================== Figure 5 (explanation workflows)
def figure_workflows():
    fig, ax = canvas(W, 4.35)
    bw, bh, gap = 1.09, 0.62, 0.18
    xs = [0.05 + i * (bw + gap) for i in range(5)]
    # (a) quick explanation
    label(ax, 0.05, 4.18, "(a) Quick explanation", ha="left", style="normal", weight="bold", size=10, color=INK)
    ya = 3.2
    row = [("Facts", r"$\mathcal{F}$", "det"), ("Look-up", r"$\leq 4$ tool calls", "llm"),
           ("Plan", r"$(s,\ I,\ a)$", "llm"), ("Validate", "IDs, numbers", "check"), ("Render", "re-render = equal", "det")]
    for i, (t, s, k) in enumerate(row):
        box(ax, xs[i], ya, bw, bh, t, s, k)
    for i in range(4):
        arrow(ax, (xs[i] + bw, ya + bh / 2), (xs[i + 1], ya + bh / 2))
    # Each outcome sits directly below the step that produces it.
    yo, oh, ow = 2.28, 0.5, 1.12
    outs = [(2, "Fallback", "check", "error or invalid", OKABE["vermillion"], (0, (3, 2))),
            (3, "Prose dropped,\nfacts shown", "out", "number check fails", INK2, "-"),
            (4, "Answered", "out", "passes", INK2, "-")]
    for i, t, k, why, color, ls in outs:
        cx = xs[i] + bw / 2
        box(ax, cx - ow / 2, yo, ow, oh, t, None, k, title_size=9)
        arrow(ax, (cx, ya), (cx, yo + oh), ls=ls, color=color)
        label(ax, cx - 0.07, (ya + yo + oh) / 2, why, size=9, color=color, ha="right")
    ax.plot([0.05, W - 0.05], [1.98, 1.98], color=fs.GRID, lw=1)
    # (b) portfolio review
    label(ax, 0.05, 1.78, "(b) Portfolio review", ha="left", style="normal", weight="bold", size=10, color=INK)
    yb = 0.72
    box(ax, xs[0], yb, bw, bh, "Select", "candidates", "det")
    box(ax, xs[1], yb + 0.38, bw, 0.5, "Risk", None, "det", title_size=9.5)
    box(ax, xs[1], yb - 0.26, bw, 0.5, "News (opt.)", None, "llm", title_size=9.5)
    box(ax, xs[2], yb, bw, bh, "Synthesis", "block plan", "llm")
    box(ax, xs[3], yb, bw, bh, "Validator", "re-selection", "check")
    box(ax, xs[4], yb, bw, bh, "Response", "per-section", "out")
    arrow(ax, (xs[0] + bw, yb + bh / 2 + 0.1), (xs[1], yb + 0.63))
    arrow(ax, (xs[0] + bw, yb + bh / 2 - 0.1), (xs[1], yb - 0.01))
    arrow(ax, (xs[1] + bw, yb + 0.63), (xs[2], yb + bh / 2 + 0.1))
    arrow(ax, (xs[1] + bw, yb - 0.01), (xs[2], yb + bh / 2 - 0.1))
    for i in (2, 3):
        arrow(ax, (xs[i] + bw, yb + bh / 2), (xs[i + 1], yb + bh / 2))
    label(ax, xs[1] + bw / 2, 0.24, "parallel branches", size=9)
    label(ax, xs[3] + bw / 2 + 0.6, 0.24, r"candidates $=$ fresh selection", size=9)
    fs.save(fig, FIG, "fig5_explanation_workflows")


# ============================================================== data figures
def load_results():
    return json.loads((RES / "portfolio_results.json").read_text())


def figure_frontier(pr):
    from agent.profiles import select_profiles
    from src.pipeline import run_mpt_analysis

    result = run_mpt_analysis()
    payload = result.to_dict()
    tickers = list(result.annual_expected_returns.index)
    mu = result.annual_expected_returns.to_numpy()
    cov = result.annual_covariance.to_numpy()
    frontier = payload["efficient_frontier"]
    fv = np.array([p["volatility"] for p in frontier]) * 100
    fr = np.array([p["expected_return"] for p in frontier]) * 100
    Wt = np.array([[p["weights"][t] for t in tickers] for p in frontier])
    ins = pr["in_sample"]
    assert abs(ins["GMV"]["volatility"] * 100 - fv[0]) < 1e-9, "frontier does not match recorded results"
    profiles = select_profiles(payload)

    fig, (ax, bx) = plt.subplots(2, 1, figsize=(W, 6.9), height_ratios=[1.15, 1], layout="constrained")
    # (a) frontier
    ax.plot(fv, fr, color=OKABE["blue"], lw=1.8, label="Efficient frontier (50 points)", zorder=2)
    ax.scatter(fv, fr, s=6, color=OKABE["blue"], zorder=3)
    av = np.sqrt(np.diag(cov)) * 100
    ax.scatter(av, mu * 100, s=26, facecolor="white", edgecolor=INK2, lw=1.0, zorder=3)
    offsets = {"NVDA": (6, -4, "left"), "PG": (6, -3, "left"), "JNJ": (6, -3, "left"), "XOM": (-6, 3, "right"),
               "GOOGL": (6, 1, "left"), "META": (6, -3, "left"), "JPM": (6, 2, "left"), "AMZN": (6, -3, "left"),
               "MSFT": (-6, -8, "right"), "AAPL": (6, -7, "left")}
    for t, x, y in zip(tickers, av, mu * 100):
        dx, dy, ha = offsets[t]
        ax.annotate(t, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=9, color=INK2, ha=ha)
    ms, gm, ew = ins["Maximum Sharpe"], ins["GMV"], ins["Equal weight"]
    xs = np.linspace(0, 42, 50)
    ax.plot(xs, 4 + ms["sharpe"] * xs, color=MUTED, lw=1.0, ls=(0, (4, 2)), zorder=1,
            label=r"Capital allocation line ($r_f=4\%$)")
    ax.scatter(gm["volatility"] * 100, gm["expected_return"] * 100, marker="s", s=55, color=OKABE["blue"],
               edgecolor="white", lw=1.0, zorder=6, label=f"GMV (Sharpe {gm['sharpe']:.2f})")
    ax.scatter(ms["volatility"] * 100, ms["expected_return"] * 100, marker="*", s=150, color=OKABE["vermillion"],
               edgecolor="white", lw=0.8, zorder=7, label=f"Maximum Sharpe ({ms['sharpe']:.2f})")
    ax.scatter(ew["volatility"] * 100, ew["expected_return"] * 100, marker="D", s=38, color=OKABE["black"],
               edgecolor="white", lw=0.8, zorder=6, label=f"Equal weight ({ew['sharpe']:.2f})")
    for name, dxy in (("low", (-9, -11)), ("medium", (-11, 6)), ("high", (9, -13))):
        p = ins[f"Profile: {name}"]
        ax.scatter(p["volatility"] * 100, p["expected_return"] * 100, s=120, facecolor="none",
                   edgecolor=INK, lw=1.2, zorder=8, label="Low / medium / high profile" if name == "low" else None)
        ax.annotate(name, (p["volatility"] * 100, p["expected_return"] * 100), xytext=dxy,
                    textcoords="offset points", fontsize=9.5, color=INK, ha="left" if dxy[0] > 0 else "right")
    ax.set_xlabel(r"Annualised volatility $\sigma_p$ (%)")
    ax.set_ylabel(r"Historical expected return $\mu_p$ (%)")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 85)
    ax.legend(loc="upper left", fontsize=9, handlelength=1.8, borderaxespad=0.3)
    ax.set_title("(a) Efficient frontier, 2021–2025 (in sample)", loc="left")

    # (b) composition: seven named holdings in fixed order plus Other; hatches keep bands apart in grayscale.
    named = ["JNJ", "PG", "MSFT", "XOM", "NVDA", "JPM", "GOOGL"]
    other = [t for t in tickers if t not in named]
    cols = [OKABE["green"], OKABE["yellow"], OKABE["purple"], OKABE["vermillion"], OKABE["blue"],
            OKABE["sky"], OKABE["orange"], "#BDBDBD"]
    hatches = ["", "..", "", "//", "", "\\\\", "xx", ""]
    stacks = [Wt[:, tickers.index(t)] * 100 for t in named] + [Wt[:, [tickers.index(t) for t in other]].sum(axis=1) * 100]
    labels = named + ["Other (" + ", ".join(other) + ")"]
    polys = bx.stackplot(fv, *stacks, colors=cols, edgecolor="white", linewidth=0.6)
    for poly, h in zip(polys, hatches):
        poly.set_hatch(h)
        poly.set_edgecolor("white")
    mpl_lw = plt.rcParams["hatch.linewidth"]
    for name in ("low", "medium", "high"):
        idx = profiles[name].selection["frontier_index"]
        bx.axvline(fv[idx], color=INK, lw=0.9, ls=(0, (3, 2)))
        bx.text(fv[idx] + 0.4, 3, name, fontsize=9.5, color=INK, ha="left", va="bottom",
                bbox={"fc": "white", "ec": "none", "pad": 0.8, "alpha": 0.9})
    cum = np.cumsum(np.vstack(stacks), axis=0)
    for j, lab in enumerate(labels[:-1]):
        lower = cum[j - 1] if j else np.zeros_like(cum[0])
        thick = cum[j] - lower
        # Label each band where it is widest, away from both edges of the plot.
        i = 6 + int(np.argmax(thick[6:-6]))
        if thick[i] > 11:
            bx.text(fv[i], lower[i] + thick[i] / 2, lab, fontsize=9.5, color=INK, ha="center", va="center",
                    bbox={"fc": "white", "ec": "none", "pad": 0.6, "alpha": 0.8})
    bx.set_xlim(fv[0], fv[-1])
    bx.set_ylim(0, 100)
    bx.set_xlabel(r"Frontier volatility $\sigma_k$ (%)")
    bx.set_ylabel(r"Weight $w_{k,i}$ (%)")
    bx.set_title("(b) Weights along the frontier", loc="left")
    bx.grid(False)
    bx.legend(handles=[Patch(facecolor=c, hatch=h, edgecolor="white", label=l) for c, h, l in zip(cols, hatches, labels)],
              loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=4, fontsize=9, handlelength=1.4,
              columnspacing=1.2)
    del mpl_lw
    fs.save(fig, FIG, "fig4_efficient_frontier")


def figure_walkforward(pr):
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

    fig, (aw, ad) = plt.subplots(2, 1, figsize=(W, 5.0), sharex=True, height_ratios=[1.6, 1], layout="constrained")
    ends = {}
    for key, (lab, color, ls, mk) in STRATEGY.items():
        r = res[WF_KEYS[key]]["gross"]
        wealth = np.cumprod(1 + r)
        dd = wealth / np.maximum.accumulate(wealth) - 1
        kw = dict(color=color, ls=ls, lw=1.4, marker=mk, markevery=60, ms=4.5)
        aw.plot(index, wealth, **kw)
        ad.plot(index, dd * 100, label=lab, **kw)
        ends[key] = wealth[-1]
    order = sorted(ends, key=lambda k: ends[k])
    pos, last = {}, -np.inf
    for k in order:
        pos[k] = last = max(np.log10(ends[k]), last + 0.055)
    for k in order:
        aw.annotate(f"{STRATEGY[k][0]} {table[WF_KEYS[k]]['sharpe']:.2f}", (index[-1], ends[k]),
                    xytext=(index[-1] + np.timedelta64(15, "D"), 10 ** pos[k]), textcoords="data",
                    fontsize=9, color=INK, va="center")
    aw.set_yscale("log")
    aw.set_yticks([1, 1.5, 2, 3, 4, 6])
    aw.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    aw.yaxis.set_minor_formatter(NullFormatter())
    aw.set_ylabel("Growth of 1 (log scale)")
    aw.set_title("(a) Wealth, gross of costs; end labels give the Sharpe ratio", loc="left")
    aw.set_xlim(index[0], index[-1] + np.timedelta64(330, "D"))
    ad.set_ylabel("Drawdown (%)")
    ad.set_title("(b) Drawdown from the running peak", loc="left")
    ad.set_ylim(-35, 2)
    ad.xaxis.set_major_locator(mdates.YearLocator())
    ad.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.legend(*ad.get_legend_handles_labels(), loc="outside lower center", ncol=5, fontsize=9,
               handlelength=2.4, columnspacing=0.9)
    fs.save(fig, FIG, "fig6_walkforward")

    boot = pe.bootstrap_weights(returns, pe.BOOTSTRAP_DRAWS)
    for name in ("GMV", "MaxSharpe"):
        rec = np.array([pr["bootstrap"][name]["mean"][t] for t in tickers])
        assert np.allclose(boot[name].mean(axis=0), rec, atol=1e-12), f"bootstrap {name} does not match"
    fig, ax = plt.subplots(figsize=(W, 3.1), layout="constrained")
    pos = np.arange(len(tickers))
    styles = (("GMV", OKABE["blue"], OKABE["blue"], "", -0.19), ("MaxSharpe", "white", OKABE["vermillion"], "////", 0.19))
    for name, face, edge, hatch, shift in styles:
        Wb = boot[name] * 100
        bp = ax.boxplot([Wb[:, i] for i in range(len(tickers))], positions=pos + shift, widths=0.32,
                        patch_artist=True, showfliers=False,
                        medianprops={"color": "white" if face != "white" else edge, "lw": 1.4},
                        whiskerprops={"color": edge, "lw": 1.0}, capprops={"color": edge, "lw": 1.0})
        for b in bp["boxes"]:
            b.set_facecolor(face)
            b.set_edgecolor(edge)
            b.set_hatch(hatch)
    ax.set_xticks(pos, tickers)
    ax.set_ylabel(r"Weight $w_i^{(b)}$ (%)")
    ax.grid(axis="x", visible=False)
    l1g = pr["bootstrap"]["GMV"]["mean_l1_from_full_sample"]
    l1m = pr["bootstrap"]["MaxSharpe"]["mean_l1_from_full_sample"]
    ax.legend(handles=[Patch(facecolor=OKABE["blue"], edgecolor=OKABE["blue"], label=f"GMV (mean $L_1$ shift {l1g:.2f})"),
                       Patch(facecolor="white", edgecolor=OKABE["vermillion"], hatch="////",
                             label=f"Maximum Sharpe (mean $L_1$ shift {l1m:.2f})")],
              loc="upper left", fontsize=9)
    fs.save(fig, FIG, "fig7_bootstrap")


def figure_a1():
    cs = json.loads((REPO / "paper" / "results" / "covariance_study.json").read_text())
    fr = json.loads((REPO / "forecast" / "results" / "results.json").read_text())
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(W, 6.0), layout="constrained")

    names = {"sample": "Sample (baseline)", "lw_identity": "LW, identity", "lw_cc": "LW, const. corr.",
             "ewma_0.94": r"EWMA $\lambda=0.94$", "ewma_0.97": r"EWMA $\lambda=0.97$",
             "blend_adaptive": "Adaptive blend", "average_1to4": "Average of four"}
    offs = {"sample": (34, 40), "lw_cc": (34, 14), "lw_identity": (34, -26), "average_1to4": (6, 6),
            "blend_adaptive": (6, -16), "ewma_0.97": (8, 24), "ewma_0.94": (6, 14)}
    res = cs["settings"]["primary"]["results"]
    for k, lab in names.items():
        g = res[k]["gmv"]
        perf = g["performance"]["test"]
        vol = perf["ann_vol"] * 100
        lo, hi = (v * 100 for v in perf["ann_vol_ci95"])
        to = g["avg_turnover"] * 100
        base = k == "sample"
        ax.errorbar(to, vol, yerr=[[vol - lo], [hi - vol]], fmt="s" if base else "o", ms=6 if base else 5,
                    color=OKABE["blue"] if base else INK2, mfc=OKABE["blue"] if base else "white", lw=0.9, capsize=3)
        dx, dy = offs[k]
        ax.annotate(lab, (to, vol), xytext=(dx, dy), textcoords="offset points", fontsize=9, color=INK,
                    ha="right" if dx < 0 else "left", zorder=5,
                    bbox={"fc": "white", "ec": "none", "pad": 0.5, "alpha": 0.92},
                    arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.6} if abs(dy) > 10 else None)
    ax.set_xscale("log")
    ax.set_xticks([5, 10, 20, 50])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(4.5, 90)
    ax.set_xlabel("Mean one-way turnover per rebalance (%, log scale)")
    ax.set_ylabel("Realised GMV volatility (%)")
    ax.set_title("(a) Covariance estimator: GMV, test period 2024–2025, 95% intervals", loc="left")

    pm, tab = fr["prediction_metrics"], fr["portfolio"]["table"]
    lab = {"hist_mean": "Historical mean (baseline)", "momentum_12m": "Momentum 12m", "ridge": "Ridge",
           "gbt": "Gradient-boosted trees", "blend_ridge": "Ridge + hist. blend", "blend_gbt": "GBT + hist. blend",
           "bayes_stein": "Bayes–Stein", "xs_ridge": "Cross-sectional Ridge", "combo": "BS + XS Ridge"}
    off = {"gbt": (0, 8, "left"), "momentum_12m": (5, -12, "left"), "ridge": (5, 3, "left"),
           "blend_ridge": (5, 3, "left"), "blend_gbt": (5, 6, "left"), "hist_mean": (-7, -11, "right"),
           "bayes_stein": (6, 2, "left"), "xs_ridge": (-7, -2, "right"), "combo": (6, -3, "left")}
    for k, l in lab.items():
        x, y = pm[k]["r2_vs_hist_mean"], tab[f"MaxSharpe|{k}"]["sharpe"]
        base, r2 = k == "hist_mean", k in ("bayes_stein", "xs_ridge", "combo")
        bx.scatter(x, y, s=42 if base else 32, marker="s" if r2 else "o", zorder=3,
                   facecolor=OKABE["blue"] if base else (OKABE["vermillion"] if r2 else "white"),
                   edgecolor=OKABE["blue"] if base else (OKABE["vermillion"] if r2 else INK2), lw=1.0)
        bx.annotate(l, (x, y), xytext=off[k][:2], textcoords="offset points", fontsize=9, color=INK, ha=off[k][2])
    ew = tab["EW"]["sharpe"]
    bx.axhline(ew, color=OKABE["black"], lw=1.0, ls=(0, (6, 2)))
    bx.text(-0.245, ew + 0.03, f"Equal weight {ew:.2f}", fontsize=9, color=INK, va="bottom")
    bx.axvline(0, color=MUTED, lw=0.8)
    bx.set_xlabel(r"Forecast $R^2_{\mathrm{OOS}}$ relative to the historical mean")
    bx.set_ylabel("Sharpe ratio, max-Sharpe portfolio")
    bx.set_title("(b) Expected-return input: walk-forward 2023–2025 (squares: round 2)", loc="left")
    bx.set_xlim(-0.25, 0.07)
    bx.set_ylim(0.8, 2.08)
    fs.save(fig, FIG, "figA1_estimation_sensitivity")


if __name__ == "__main__":
    fs.apply()
    pr = load_results()
    figure1()
    figure2()
    figure_workflows()
    figure_frontier(pr)
    figure_walkforward(pr)
    figure_a1()
