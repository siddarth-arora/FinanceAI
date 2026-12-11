"""Revised figures for the draft manuscript (paper/draft/figures/).

Run from the repository root after rerun_offline.py:

    python paper/draft/experiments/make_figures.py

Data figures read paper/draft/results/portfolio_results.json (this revision),
paper/results/covariance_study.json and forecast/results/results.json. The
walk-forward curves and bootstrap draws are recomputed with the unchanged
functions and seeds of paper/experiments/portfolio_experiments.py and checked
against the recorded summary statistics before anything is drawn.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
sys.path.insert(0, str(REPO / "paper" / "experiments"))
sys.path.insert(0, str(REPO))

import common  # noqa: E402
from common import INK, INK_2, MUTED, GRID, SERIES, set_style  # noqa: E402

FIG = DRAFT / "figures"
RES = DRAFT / "results"
FIG.mkdir(exist_ok=True)

import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = SERIES
# Strategy identity is fixed across every figure.
STRATEGY = {
    "EW": ("Equal weight", YELLOW, (0, (5, 1.5))),
    "GMV": ("GMV", AQUA, "-"),
    "MaxSharpe": ("Maximum Sharpe", ORANGE, "-"),
    "Medium": ("Medium profile", BLUE, (0, (1, 1))),
    "High": ("High profile", VIOLET, (0, (6, 2, 1, 2))),
}


def save(fig, name: str) -> None:
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)
    print("saved", name)


# ============================================================== schematic helpers
def tint(hex_color: str, amount: float = 0.88):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return (r + (1 - r) * amount, g + (1 - g) * amount, b + (1 - b) * amount)


def box(ax, x, y, w, h, title, body="", color=BLUE, ts=7.6, bs=6.4, dashed=False, fill=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.003,rounding_size=0.008",
                                fc=fill or tint(color), ec=color, lw=0.9, ls=(0, (3, 2)) if dashed else "-"))
    if body:
        fig_h = ax.figure.get_figheight()
        pad = 0.035 / fig_h
        title_lines = title.count("\n") + 1
        title_h = title_lines * ts * 1.3 / 72 / fig_h
        ax.text(x + w / 2, y + h - pad, title, ha="center", va="top", fontsize=ts, weight="bold", color=INK)
        # Body is centred in the space left under the title.
        ax.text(x + w / 2, y + (h - pad - title_h) / 2, body, ha="center", va="center", fontsize=bs,
                color=INK_2, linespacing=1.25)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=ts, weight="bold", color=INK)


def arrow(ax, p, q, color=INK_2, lw=0.9, ls="-", style="-|>", rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=8, color=color, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0.5, shrinkB=0.5))


def note(ax, x, y, text, color=INK_2, size=6.2, ha="center", style="italic", weight="normal"):
    ax.text(x, y, text, ha=ha, va="center", fontsize=size, color=color, style=style, weight=weight)


def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


# ============================================================== Figure 1
def figure1():
    fig, ax = canvas(7.0, 2.4)
    top, h, w = 0.50, 0.36, 0.28
    stages = [
        (0.02, "1  Quantitative optimisation", "historical $\\mu$ and $\\Sigma$ from a frozen\nfive-year price snapshot; long-only\nGMV, maximum Sharpe and a\n50-point efficient frontier", BLUE),
        (0.36, "2  Grounded explanation", "language model selects identifiers of\nPython-written facts; free prose is\nadmitted only if every figure appears\nin the facts it cites", VIOLET),
        (0.70, "3  Decision support", "low / medium / high profiles and\npreference buckets, exact INR or USD\ntargets, dashboard, question\nanswering and portfolio review", AQUA),
    ]
    for x, t, b, c in stages:
        box(ax, x, top, w, h, t, b, c, ts=8, bs=6.6)
    mid = top + h / 2
    arrow(ax, (0.30, mid), (0.36, mid), lw=1.2)
    arrow(ax, (0.64, mid), (0.70, mid), lw=1.2)
    note(ax, 0.33, mid + 0.05, "verified\nresults", size=5.8)
    note(ax, 0.67, mid + 0.05, "cited facts,\nvalidated text", size=5.8)
    arrow(ax, (0.76, top), (0.58, top), color=MUTED, ls=(0, (3, 2)), rad=-0.6)
    note(ax, 0.67, top - 0.235, "investor question (untrusted input)", size=6)
    box(ax, 0.02, 0.03, 0.96, 0.19, "Deterministic verification layer (offline, tested)",
        "constraint and feasibility checks  ·  metric recomputation  ·  exact Decimal allocation with reconciled display\n"
        "fact-identifier and number validation  ·  exact re-rendering  ·  fresh re-selection check  ·  mandatory provenance and disclaimer",
        ORANGE, ts=7.6, bs=6.3)
    for x in (0.16, 0.42, 0.88):
        arrow(ax, (x, 0.22), (x, top), style="<|-|>", color=ORANGE, lw=0.8)
    ax.text(0.5, 0.975, "Every number shown to the investor is computed in Python; the language model never calculates or edits one.",
            ha="center", va="top", fontsize=7, color=INK_2, style="italic")
    save(fig, "fig1_concept")


# ============================================================== Figure 2
def figure2():
    fig, ax = canvas(7.0, 5.9)
    L, R = 0.115, 0.735                      # main column
    lanes = [  # y, height, label, colour
        (0.885, 0.095, "Data", BLUE),
        (0.680, 0.150, "Baseline\nsrc/", BLUE),
        (0.485, 0.145, "Decision\nagent/", AQUA),
        (0.235, 0.200, "Explanation\nagent/, review/", VIOLET),
        (0.020, 0.165, "Service and\ninterface", ORANGE),
    ]
    for y, h, name, c in lanes:
        ax.add_patch(FancyBboxPatch((0.005, y), R - 0.005 + 0.01, h, boxstyle="round,pad=0,rounding_size=0.008",
                                    fc=tint(c, 0.955), ec="none"))
        ax.text(0.058, y + h / 2, name, ha="center", va="center", fontsize=7, weight="bold", color=c)

    # Data
    box(ax, L, 0.895, 0.20, 0.075, "download_data.py", "explicit Yahoo request only", BLUE)
    box(ax, 0.43, 0.895, 0.295, 0.075, "stock_prices.parquet (frozen)", "1,255 trading days × 10 adjusted closes", BLUE)
    arrow(ax, (L + 0.20, 0.925), (0.43, 0.925))
    note(ax, 0.373, 0.95, "validate, save,\nround-trip check", size=5.4)

    # Baseline
    xs, ws = [L, 0.272, 0.43, 0.595], [0.145, 0.145, 0.15, 0.14]
    items = [("data_loader", "schema, dates,\nticker order"), ("returns", "simple returns,\n$\\mu$, $\\Sigma$ ×252"),
             ("optimizer", "SLSQP: GMV, max\nSharpe, frontier"), ("pipeline", "run_mpt_analysis()\n→ JSON contract")]
    for (t, b), x, w in zip(items, xs, ws):
        box(ax, x, 0.695, w, 0.115, t, b, BLUE)
    for i in range(3):
        arrow(ax, (xs[i] + ws[i], 0.752), (xs[i + 1], 0.752))
    arrow(ax, (0.58, 0.895), (0.58, 0.81), color=INK_2)
    note(ax, 0.66, 0.855, "no network below this line", color=RED, size=5.8)

    # Decision
    xs, ws = [L, 0.33, 0.52], [0.195, 0.17, 0.215]
    items = [("profiles", "low / medium / high =\nexisting frontier points"),
             ("preferences", "conservative, balanced,\ngrowth buckets"),
             ("allocation, formatting", "$A_i = M w_i$ in Decimal;\nlargest-remainder display")]
    for (t, b), x, w in zip(items, xs, ws):
        box(ax, x, 0.50, w, 0.115, t, b, AQUA)
    arrow(ax, (0.665, 0.695), (0.665, 0.615))
    note(ax, 0.52, 0.655, "read-only payload (weights never edited)", size=5.8)

    # Explanation: two parallel consumers
    box(ax, L, 0.245, 0.30, 0.175, "Quick explain: run_agent()",
        "tools (4 read-only) → fact catalogue\n→ ≤2 Groq Responses requests\n(gpt-oss-20b) → plan and number\nguardrails → Python renderer", VIOLET, bs=6.1)
    box(ax, 0.435, 0.245, 0.30, 0.175, "Portfolio review: run_review()",
        "select → risk and news in parallel\n→ synthesis → deterministic validator;\nopt-in Alpaca news and ChatGroq\nstages (strict JSON, temperature 0)", VIOLET, bs=6.1)
    arrow(ax, (0.26, 0.50), (0.26, 0.42))
    arrow(ax, (0.585, 0.50), (0.585, 0.42))
    note(ax, 0.425, 0.455, "selectors reused unchanged", size=5.8)

    # Service
    box(ax, L, 0.035, 0.17, 0.13, "analytics/", "breakdowns, correlations,\nin-sample buy-and-hold\n(labelled hindsight)", ORANGE, bs=6.0)
    box(ax, 0.305, 0.035, 0.21, 0.13, "FastAPI (api/)", "profile name or frontier\nindex only; money as\ndecimal strings; sanitised", ORANGE, bs=6.0)
    box(ax, 0.545, 0.035, 0.19, 0.13, "Next.js dashboard", "seven pages; formats\nAPI values only", ORANGE, bs=6.0)
    arrow(ax, (L + 0.17, 0.10), (0.305, 0.10))
    arrow(ax, (0.515, 0.10), (0.545, 0.10), style="<|-|>")
    arrow(ax, (0.41, 0.245), (0.41, 0.165))
    note(ax, 0.47, 0.205, "JSON responses", size=5.8)

    # Research column (off the request path)
    ax.add_patch(FancyBboxPatch((0.765, 0.02), 0.23, 0.96, boxstyle="round,pad=0,rounding_size=0.008",
                                fc=tint(MUTED, 0.93), ec=MUTED, lw=0.8, ls=(0, (3, 2))))
    ax.text(0.88, 0.965, "Research only\n(offline; not on the request path)", ha="center", va="top", fontsize=7,
            weight="bold", color=INK_2)
    note(ax, 0.88, 0.875, "import src/ and agent/;\nnothing imports them", size=5.6)
    research = [
        (0.66, "paper/experiments/", "walk-forward, costs,\nbootstrap, covariance\nstudy, guardrail stress"),
        (0.45, "forecast/", "21-day return forecasts\nas alternative $\\mu$\n(baseline unchanged)"),
        (0.24, "benchmarks/", "40-case portfolio-review\nbenchmark (10 dev,\n30 held-out)"),
        (0.035, "tests/", "558 Python tests,\nnetwork blocked;\n22 dashboard tests"),
    ]
    for y, t, b in research:
        box(ax, 0.78, y, 0.20, 0.165, t, b, INK_2, fill="white", bs=6.0)
    arrow(ax, (0.735, 0.752), (0.78, 0.76), color=MUTED, ls=(0, (3, 2)))
    save(fig, "fig2_architecture")


# ============================================================== Figure 4
def figure4():
    fig, ax = canvas(7.0, 6.6)
    # ---------------- (a) quick explain
    ax.text(0.01, 0.985, "(a) Quick explain: run_agent(), at most two model requests", ha="left", va="top",
            fontsize=8, weight="bold", color=INK)
    nodes = ["load_analysis", "build_profiles", "select_buckets", "fetch_news", "allocate", "explain", "guardrail"]
    x0, w, gap, y = 0.01, 0.128, 0.0133, 0.875
    for i, n in enumerate(nodes):
        c = VIOLET if n in ("explain", "guardrail") else AQUA
        box(ax, x0 + i * (w + gap), y, w, 0.055, n, color=c, ts=6.6)
        if i:
            arrow(ax, (x0 + i * (w + gap) - gap, y + 0.0275), (x0 + i * (w + gap), y + 0.0275))
    note(ax, 0.35, 0.858, "deterministic nodes: no model involved; baseline and allocation errors propagate", size=6)
    note(ax, 0.86, 0.858, "detail below", color=VIOLET, size=6, weight="bold", style="normal")

    yb, hb = 0.665, 0.165
    det = [(0.01, 0.175, "Fact catalogue", "profile, asset, frontier,\nallocation, bucket and\nconcept facts written\nby Python", ORANGE),
           (0.205, 0.18, "Request 1: look-up", "question + 4 tool schemas;\n≤4 tool calls; closed\nargument schemas;\nreasoning effort low", VIOLET),
           (0.405, 0.18, "Request 2: plan", "strict JSON schema:\nstatus, fact_ids, optional\nanswer; reasoning\neffort medium", VIOLET),
           (0.605, 0.185, "validate_plan", "known, unique IDs; ≤12\nfacts; every number in\nthe answer must occur\nin the cited facts", RED),
           (0.81, 0.18, "render, verify", "Python renders text,\nwarnings, provenance,\ndisclaimer; re-render\nmust match exactly", RED)]
    for x, w_, t, b, c in det:
        box(ax, x, yb, w_, hb, t, b, c, bs=6.0)
    for a, b_ in ((0.185, 0.205), (0.385, 0.405), (0.585, 0.605), (0.79, 0.81)):
        arrow(ax, (a, yb + hb / 2), (b_, yb + hb / 2))

    yo, ho = 0.505, 0.115
    outs = [(0.01, "Labelled fallback", "missing key, provider error or invalid\nplan: deterministic plan + keyword\nconcepts; never marked as answered", BLUE),
            (0.345, "Prose rejected, facts kept", "an answer with an untraceable figure\nis discarded (answer_rejected);\nthe cited facts are still shown", YELLOW),
            (0.68, "Answered (mode = llm)", "validated prose + rendered cited\nfacts + provenance, warnings,\ndisclaimer", GREEN)]
    for x, t, b, c in outs:
        box(ax, x, yo, 0.31, ho, t, b, c, bs=6.0)
    arrow(ax, (0.30, yb), (0.17, yo + ho), color=BLUE, ls=(0, (3, 2)))
    arrow(ax, (0.69, yb), (0.50, yo + ho), color=YELLOW)
    arrow(ax, (0.90, yb), (0.84, yo + ho), color=GREEN)

    ax.plot([0.01, 0.99], [0.475, 0.475], color=GRID, lw=1)

    # ---------------- (b) portfolio review
    ax.text(0.01, 0.455, "(b) Portfolio review: run_review(), LangGraph StateGraph with a parallel branch", ha="left",
            va="top", fontsize=8, weight="bold", color=INK)
    yr, hr = 0.235, 0.17
    box(ax, 0.01, yr + 0.035, 0.10, 0.10, "load", "frozen\nsnapshot", AQUA, bs=6.0)
    box(ax, 0.135, yr + 0.02, 0.15, 0.13, "Portfolio\nselection", "\nprofiles or buckets;\ncandidate IDs bound\nto snapshot + inputs", AQUA, bs=5.9)
    box(ax, 0.315, 0.335, 0.20, 0.085, "Risk", "scoped facts: weight, volatility,\nvariance share, sectors, warnings", AQUA, bs=5.8)
    box(ax, 0.315, 0.225, 0.20, 0.095, "News (opt-in)", "Alpaca REST; stale, off-scope,\nduplicate items dropped; LLM\nclassifies spans (opt-in)", MAGENTA, bs=5.6)
    box(ax, 0.545, yr + 0.02, 0.17, 0.13, "Synthesis", "LLM plan of templated\nblocks citing fact IDs\n(opt-in ChatGroq),\nor fixed rules", VIOLET, bs=5.9)
    box(ax, 0.745, yr + 0.02, 0.245, 0.13, "Deterministic validator", "cited IDs and scopes exist; mandatory\nwarnings kept; candidates and\nallocation equal a fresh selection;\nexact re-render", RED, bs=5.8)
    arrow(ax, (0.11, yr + 0.085), (0.135, yr + 0.085))
    arrow(ax, (0.285, yr + 0.10), (0.315, 0.377))
    arrow(ax, (0.285, yr + 0.07), (0.315, 0.272))
    arrow(ax, (0.515, 0.377), (0.545, yr + 0.10))
    arrow(ax, (0.515, 0.272), (0.545, yr + 0.07))
    arrow(ax, (0.715, yr + 0.085), (0.745, yr + 0.085))
    note(ax, 0.415, 0.212, "risk and news run in parallel; one multi-source join", size=5.8)

    ys = 0.04
    box(ax, 0.01, ys, 0.48, 0.15, "Degradation is per section",
        "news failure → news.status and reason, rest unchanged\nmodel failure or invalid plan → labelled overview,\nquestion_answered = false\nforecast-only question → unsupported without a model call", BLUE, bs=6.0)
    box(ax, 0.51, ys, 0.48, 0.15, "What never reaches the model or the reader",
        "credentials, provider error bodies, dataset paths and\narticle URLs are stripped; links are never fetched;\nclient-supplied weights are rejected (422);\nevery figure in the text is rendered by Python", ORANGE, bs=6.0)
    arrow(ax, (0.87, yr + 0.02), (0.75, ys + 0.15), color=MUTED)
    save(fig, "fig4_explanation_workflows")


# ============================================================== data figures
def load_results():
    return json.loads((RES / "portfolio_results.json").read_text())


def figure3(pr):
    from src.pipeline import run_mpt_analysis
    from agent.profiles import select_profiles

    result = run_mpt_analysis()
    payload = result.to_dict()
    tickers = list(result.annual_expected_returns.index)
    mu = result.annual_expected_returns.to_numpy()
    cov = result.annual_covariance.to_numpy()
    frontier = payload["efficient_frontier"]
    fv = np.array([p["volatility"] for p in frontier]) * 100
    fr = np.array([p["expected_return"] for p in frontier]) * 100
    W = np.array([[p["weights"][t] for t in tickers] for p in frontier])
    ins = pr["in_sample"]
    assert abs(ins["GMV"]["volatility"] * 100 - fv[0]) < 1e-9, "frontier does not match recorded results"
    profiles = select_profiles(payload)

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.35), gridspec_kw={"width_ratios": [1.12, 1]})
    ax = axes[0]
    ax.plot(fv, fr, color=BLUE, lw=1.8, zorder=2, label="Efficient frontier (50 points)")
    ax.scatter(fv, fr, s=5, color=BLUE, zorder=3)
    av = np.sqrt(np.diag(cov)) * 100
    ax.scatter(av, mu * 100, s=22, facecolor="white", edgecolor=INK_2, lw=0.9, zorder=3, label="Individual stocks")
    offsets = {"NVDA": (5, -3, "left"), "PG": (5, -2, "left"), "JNJ": (5, -3, "left"), "XOM": (-5, 3, "right"),
               "GOOGL": (5, 2, "left"), "META": (5, -1, "left"), "JPM": (5, 2, "left"), "AMZN": (5, -2, "left"),
               "MSFT": (-5, -7, "right"), "AAPL": (5, -6, "left")}
    for t, x, y in zip(tickers, av, mu * 100):
        dx, dy, ha = offsets[t]
        ax.annotate(t, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=6.3, color=INK_2, ha=ha)
    ms, gm, ew = ins["Maximum Sharpe"], ins["GMV"], ins["Equal weight"]
    xs = np.linspace(0, 40, 50)
    ax.plot(xs, 4 + ms["sharpe"] * xs, color=MUTED, lw=0.9, ls=(0, (4, 2)), zorder=1,
            label="Capital allocation line ($r_f$ = 4%)")
    ax.scatter(gm["volatility"] * 100, gm["expected_return"] * 100, marker="s", s=46, color=AQUA,
               edgecolor="white", lw=1.2, zorder=6, label=f"GMV (Sharpe {gm['sharpe']:.2f})")
    ax.scatter(ms["volatility"] * 100, ms["expected_return"] * 100, marker="*", s=120, color=ORANGE,
               edgecolor="white", lw=0.8, zorder=7, label=f"Maximum Sharpe ({ms['sharpe']:.2f})")
    ax.scatter(ew["volatility"] * 100, ew["expected_return"] * 100, marker="D", s=34, color=YELLOW,
               edgecolor="white", lw=1, zorder=6, label=f"Equal weight ({ew['sharpe']:.2f})")
    for name, dxy in (("low", (-8, -9)), ("medium", (-9, 7)), ("high", (8, -12))):
        p = ins[f"Profile: {name}"]
        ax.scatter(p["volatility"] * 100, p["expected_return"] * 100, s=95, facecolor="none", edgecolor=VIOLET,
                   lw=1.2, zorder=8, label="Low / medium / high profiles" if name == "low" else None)
        ax.annotate(f"{name} (pt {p['frontier_index']})", (p["volatility"] * 100, p["expected_return"] * 100),
                    xytext=dxy, textcoords="offset points", fontsize=6.3, color=INK,
                    ha="left" if dxy[0] > 0 else "right")
    ax.set_xlabel("Annualised volatility (%)")
    ax.set_ylabel("Annualised historical expected return (%)")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 84)
    ax.legend(loc="upper left", frameon=True, framealpha=0.95, edgecolor="none", fontsize=6.0, handlelength=1.6,
              borderaxespad=0.2)
    ax.set_title("(a) In-sample frontier, 2021–2025", loc="left", fontsize=8.5)

    # (b) composition along the frontier: seven named series in fixed order, the rest folded into Other.
    ax = axes[1]
    peak = W.max(axis=0)
    named = [t for t in ("JNJ", "PG", "MSFT", "XOM", "NVDA", "JPM", "GOOGL") if t in tickers]
    other = [t for t in tickers if t not in named]
    cols = [AQUA, YELLOW, MAGENTA, ORANGE, VIOLET, BLUE, GREEN]
    stacks = [W[:, tickers.index(t)] * 100 for t in named] + [W[:, [tickers.index(t) for t in other]].sum(axis=1) * 100]
    labels = named + [f"Other ({', '.join(other)})"]
    ax.stackplot(fv, *stacks, colors=cols + ["#c9c8c3"], edgecolor="white", linewidth=0.6)
    for name in ("low", "medium", "high"):
        idx = profiles[name].selection["frontier_index"]
        ax.axvline(fv[idx], color=INK, lw=0.7, ls=(0, (2, 2)))
        ax.text(fv[idx] + 0.4, 3, name, fontsize=6.3, color=INK, ha="left", va="bottom",
                bbox={"fc": "white", "ec": "none", "pad": 0.8, "alpha": 0.85})
    # Direct labels only where a band is wide enough, away from the left edge.
    cum = np.cumsum(np.vstack(stacks), axis=0)
    for j, lab in enumerate(labels[:-1]):
        lower = cum[j - 1] if j else np.zeros_like(cum[0])
        thick = cum[j] - lower
        i = 3 + int(np.argmax(thick[3:]))
        if thick[i] > 9:
            ax.text(fv[i], lower[i] + thick[i] / 2, lab, fontsize=6.3, color=INK, ha="center", va="center")
    ax.set_xlim(fv[0], fv[-1])
    ax.set_ylim(0, 100)
    ax.set_xlabel("Frontier volatility (%)")
    ax.set_ylabel("Weight (%)")
    ax.set_title("(b) Composition of the 50 frontier points", loc="left", fontsize=8.5)
    ax.legend(handles=[Patch(color=c, label=l) for c, l in zip(cols + ["#c9c8c3"], labels)][::-1], fontsize=5.8,
              loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, handlelength=1.0)
    ax.grid(False)
    fig.tight_layout(w_pad=1.0)
    save(fig, "fig3_efficient_frontier")


def figure6(pr):
    import portfolio_experiments as pe
    from src.data_loader import load_stock_prices
    from src.returns import calculate_daily_returns

    returns = calculate_daily_returns(load_stock_prices())
    tickers = list(returns.columns)
    res, index, *_ = pe.walk_forward(returns, 504)
    table = pr["walk_forward"]["504"]["table"]
    keys = {"EW": "EW", "GMV": "GMV|sample", "MaxSharpe": "MaxSharpe|sample", "Medium": "Medium|sample",
            "High": "High|sample"}
    for k in keys.values():
        cum = float(np.prod(1 + res[k]["gross"]) - 1)
        assert abs(cum - table[k]["cum_return"]) < 1e-9, f"walk-forward {k} does not match recorded results"
    boot = pe.bootstrap_weights(returns, pe.BOOTSTRAP_DRAWS)
    for name in ("GMV", "MaxSharpe"):
        mean = boot[name].mean(axis=0)
        rec = np.array([pr["bootstrap"][name]["mean"][t] for t in tickers])
        assert np.allclose(mean, rec, atol=1e-12), f"bootstrap {name} does not match recorded results"

    fig = plt.figure(figsize=(7.2, 5.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1], width_ratios=[1.25, 1], hspace=0.42, wspace=0.28)
    axw = fig.add_subplot(gs[0, 0])
    axd = fig.add_subplot(gs[1, 0], sharex=axw)
    axb = fig.add_subplot(gs[:, 1])
    ends = {}
    for key, (label, color, ls) in STRATEGY.items():
        r = res[keys[key]]["gross"]
        wealth = np.cumprod(1 + r)
        dd = wealth / np.maximum.accumulate(wealth) - 1
        axw.plot(index, wealth, color=color, ls=ls, lw=1.3)
        ends[key] = wealth[-1]
        axd.plot(index, dd * 100, color=color, ls=ls, lw=1.0, label=label)
    # End labels, spread apart in log space so close curves stay legible.
    order = sorted(ends, key=lambda k: ends[k])
    pos, last = {}, -np.inf
    for k in order:
        y = max(np.log10(ends[k]), last + 0.045)
        pos[k], last = y, y
    for k in order:
        label = STRATEGY[k][0]
        axw.annotate(f"{label} {table[keys[k]]['sharpe']:.2f}", (index[-1], ends[k]),
                     xytext=(index[-1] + np.timedelta64(12, "D"), 10 ** pos[k]), textcoords="data",
                     fontsize=6.0, color=INK, va="center")
    axw.set_yscale("log")
    axw.set_yticks([1, 1.5, 2, 3, 4, 6])
    axw.get_yaxis().set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
    axw.set_ylabel("Growth of 1 (log scale)")
    axw.set_title("(a) Walk-forward wealth, gross; labels give Sharpe", loc="left", fontsize=8.5)
    axw.set_xlim(index[0], index[-1] + np.timedelta64(240, "D"))
    axw.tick_params(labelbottom=False)
    axd.set_ylabel("Drawdown (%)")
    axd.set_title("(b) Drawdown from running peak", loc="left", fontsize=8.5)
    axd.set_ylim(-46, 2)
    axd.xaxis.set_major_locator(mdates.YearLocator())
    axd.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axd.legend(frameon=False, fontsize=5.8, ncol=3, loc="lower left", handlelength=2.4, columnspacing=1.0)

    pos = np.arange(len(tickers))
    for name, color, shift in (("GMV", AQUA, -0.2), ("MaxSharpe", ORANGE, 0.2)):
        Wb = boot[name] * 100
        bp = axb.boxplot([Wb[:, i] for i in range(len(tickers))], positions=pos + shift, widths=0.34, vert=False,
                         patch_artist=True, showfliers=False, medianprops={"color": "white", "lw": 1.1},
                         whiskerprops={"color": color, "lw": 0.9}, capprops={"color": color, "lw": 0.9})
        for b in bp["boxes"]:
            b.set_facecolor(color)
            b.set_edgecolor(color)
    axb.set_yticks(pos, tickers)
    axb.invert_yaxis()
    axb.set_xlabel("Weight across 300 bootstrap resamples (%)")
    axb.set_title("(c) Weight dispersion, stationary bootstrap", loc="left", fontsize=8.5)
    l1g = pr["bootstrap"]["GMV"]["mean_l1_from_full_sample"]
    l1m = pr["bootstrap"]["MaxSharpe"]["mean_l1_from_full_sample"]
    axb.legend(handles=[Patch(color=AQUA, label=f"GMV (mean $L_1$ shift {l1g:.2f})"),
                        Patch(color=ORANGE, label=f"Maximum Sharpe ({l1m:.2f})")],
               frameon=False, loc="lower right", fontsize=6.2)
    axb.grid(axis="y", visible=False)
    save(fig, "fig6_walkforward_stability")


def figure_a1():
    cs = json.loads((REPO / "paper" / "results" / "covariance_study.json").read_text())
    fr = json.loads((REPO / "forecast" / "results" / "results.json").read_text())
    names = {"sample": "Sample (baseline)", "lw_identity": "LW, identity", "lw_cc": "LW, const. corr.",
             "ewma_0.94": "EWMA 0.94", "ewma_0.97": "EWMA 0.97", "blend_adaptive": "Adaptive blend",
             "average_1to4": "Average of 1–4"}
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), gridspec_kw={"width_ratios": [1, 1]})
    ax = axes[0]
    res = cs["settings"]["primary"]["results"]
    for k, lab in names.items():
        g = res[k]["gmv"]
        perf = g["performance"]["test"]
        vol = perf["ann_vol"] * 100
        lo, hi = (v * 100 for v in perf["ann_vol_ci95"])
        to = g["avg_turnover"] * 100
        base = k == "sample"
        ax.errorbar(to, vol, yerr=[[vol - lo], [hi - vol]], fmt="o", ms=5 if base else 4,
                    color=BLUE if base else INK_2, mfc=BLUE if base else "white", lw=0.8, capsize=2)
        dx, dy = {"sample": (10, 22), "lw_cc": (12, 10), "lw_identity": (8, -16), "average_1to4": (5, 4),
                  "blend_adaptive": (5, -12), "ewma_0.97": (-5, 9), "ewma_0.94": (4, 9)}[k]
        ax.annotate(lab, (to, vol), xytext=(dx, dy), textcoords="offset points", fontsize=6.0, color=INK,
                    ha="right" if dx < 0 else "left",
                    arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.5} if abs(dy) > 9 else None)
    from matplotlib.ticker import FuncFormatter, NullFormatter
    ax.set_xscale("log")
    ax.set_xticks([5, 10, 20, 50])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(4.5, 80)
    ax.set_xlabel("Mean one-way turnover per rebalance (%, log scale)")
    ax.set_ylabel("Realised GMV volatility (%), 95% CI")
    ax.set_title("(a) Covariance estimator, GMV, 2024–2025 test", loc="left", fontsize=8.5)

    ax = axes[1]
    pm = fr["prediction_metrics"]
    tab = fr["portfolio"]["table"]
    lab = {"hist_mean": "Historical mean (baseline)", "momentum_12m": "Momentum 12m", "ridge": "Ridge",
           "gbt": "Gradient-boosted trees", "blend_ridge": "Ridge + hist. blend", "blend_gbt": "GBT + hist. blend",
           "bayes_stein": "Bayes–Stein", "xs_ridge": "Cross-sectional Ridge", "combo": "BS + XS Ridge"}
    for k, l in lab.items():
        x = pm[k]["r2_vs_hist_mean"]
        y = tab[f"MaxSharpe|{k}"]["sharpe"]
        base = k == "hist_mean"
        r2 = k in ("bayes_stein", "xs_ridge", "combo")
        ax.scatter(x, y, s=30 if base else 22, color=BLUE if base else (VIOLET if r2 else INK_2),
                   marker="o" if not r2 else "s", zorder=3, facecolor=None if base or r2 else "white")
        off = {"gbt": (0, 7, "left"), "momentum_12m": (4, -8, "left"), "ridge": (4, 2, "left"),
               "blend_ridge": (4, 2, "left"), "blend_gbt": (4, 5, "left"), "hist_mean": (-6, -9, "right"),
               "bayes_stein": (4, 2, "left"), "xs_ridge": (-4, -6, "right"), "combo": (4, -2, "left")}[k]
        ax.annotate(l, (x, y), xytext=off[:2], textcoords="offset points", fontsize=6.0, color=INK, ha=off[2])
    ew = tab["EW"]["sharpe"]
    ax.axhline(ew, color=YELLOW, lw=1.0, ls=(0, (5, 1.5)))
    ax.text(-0.235, ew + 0.03, f"Equal weight {ew:.2f}", fontsize=6.0, color=INK, va="bottom")
    ax.axvline(0, color=MUTED, lw=0.8)
    ax.set_xlabel("Forecast $R^2$ relative to the historical mean")
    ax.set_ylabel("Walk-forward Sharpe, max-Sharpe portfolio")
    ax.set_title("(b) Expected-return source, 2023–2025", loc="left", fontsize=8.5)
    ax.set_xlim(-0.25, 0.06)
    ax.set_ylim(0.8, 2.05)
    fig.tight_layout(w_pad=1.4)
    save(fig, "figA1_estimation_sensitivity")


if __name__ == "__main__":
    set_style()
    import matplotlib as mpl
    mpl.rcParams.update({"font.size": 8, "legend.fontsize": 7, "axes.titleweight": "bold"})
    pr = load_results()
    figure1()
    figure2()
    figure4()
    figure3(pr)
    figure6(pr)
    figure_a1()
