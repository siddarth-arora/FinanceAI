"""Schematic figures 1, 2 and 4 (drawn, not data). Run from the repository root:

    python paper/experiments/diagrams.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from common import FIG_DIR, INK, INK_2, MUTED, SERIES, set_style

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = SERIES


def tint(hex_color: str, amount: float = 0.86) -> tuple[float, float, float]:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return (r + (1 - r) * amount, g + (1 - g) * amount, b + (1 - b) * amount)


def box(ax, x, y, w, h, title, body="", color=BLUE, title_size=8.5, body_size=7, dashed=False, align="center",
        title_dy=0.018, body_dy=0.052):
    patch = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012",
                           fc=tint(color), ec=color, lw=1.1, ls="--" if dashed else "-")
    ax.add_patch(patch)
    if body:
        ax.text(x + w / 2, y + h - title_dy, title, ha="center", va="top", fontsize=title_size,
                weight="bold", color=INK)
        ax.text(x + w / 2 if align == "center" else x + 0.01, y + h - body_dy, body,
                ha=align, va="top", fontsize=body_size, color=INK_2, linespacing=1.3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=title_size,
                weight="bold", color=INK)
    return patch


def arrow(ax, start, end, color=INK_2, style="-|>", lw=1.0, ls="-", rad=0.0, label=None, label_pos=0.5,
          label_offset=(0, 0.012), fontsize=6.5):
    a = FancyArrowPatch(start, end, arrowstyle=style, mutation_scale=9, color=color, lw=lw, ls=ls,
                        connectionstyle=f"arc3,rad={rad}", shrinkA=1, shrinkB=1)
    ax.add_patch(a)
    if label:
        x = start[0] + (end[0] - start[0]) * label_pos + label_offset[0]
        y = start[1] + (end[1] - start[1]) * label_pos + label_offset[1]
        ax.text(x, y, label, ha="center", va="bottom", fontsize=fontsize, color=INK_2, style="italic")


def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


def save(fig, name):
    fig.savefig(FIG_DIR / f"{name}.pdf")
    fig.savefig(FIG_DIR / f"{name}.png")
    plt.close(fig)


# ----------------------------------------------------------------------------- Figure 1
def figure1():
    fig, ax = canvas(7.0, 2.55)
    top, h = 0.50, 0.38
    box(ax, 0.02, top, 0.28, h, "Quantitative optimisation",
        "Historical returns and covariance;\nGMV, Maximum Sharpe and a\n50-point efficient frontier\n(long-only, fully invested)", BLUE, title_dy=0.035, body_dy=0.11)
    box(ax, 0.36, top, 0.28, h, "Grounded AI explanation",
        "LLM chooses among verified,\nPython-written facts; any prose\nis checked figure by figure\nagainst the facts it cites", VIOLET, title_dy=0.035, body_dy=0.11)
    box(ax, 0.70, top, 0.28, h, "Investor decision support",
        "Low / medium / high profiles,\nINR or USD monetary targets,\ndashboard and question\nanswering", AQUA, title_dy=0.035, body_dy=0.11)
    mid = top + h / 2
    arrow(ax, (0.30, mid), (0.36, mid), lw=1.3)
    arrow(ax, (0.64, mid), (0.70, mid), lw=1.3)
    arrow(ax, (0.80, top), (0.56, top), rad=-0.45, ls="--", color=MUTED)
    ax.text(0.68, top - 0.115, "investor questions", ha="center", va="center", fontsize=6.5,
            color=INK_2, style="italic")
    box(ax, 0.02, 0.03, 0.96, 0.22, "Verification spine (deterministic, offline)",
        "weight and constraint checks  \u00b7  metric recomputation  \u00b7  exact decimal allocation\n"
        "fact-ID and number validation  \u00b7  exact re-rendering  \u00b7  mandatory provenance and disclaimer",
        ORANGE, body_size=7, title_dy=0.03, body_dy=0.095)
    for x in (0.16, 0.84):
        arrow(ax, (x, 0.25), (x, top), style="<|-|>", color=ORANGE, lw=0.9)
    ax.text(0.15, 0.375, "every number\noriginates here", ha="right", va="center", fontsize=6.5,
            color=INK_2, style="italic")
    ax.text(0.5, 0.985, "Figures flow one way: computed in Python, never by the language model",
            ha="center", va="top", fontsize=7.5, color=INK_2, style="italic")
    save(fig, "fig1_concept")


# ----------------------------------------------------------------------------- Figure 2
def figure2():
    fig, ax = canvas(7.0, 5.3)
    lanes = [
        (0.865, "Data", BLUE), (0.665, "Baseline\nsrc/", BLUE), (0.465, "Decision\nagent/", AQUA),
        (0.255, "Explanation\nagent/", VIOLET), (0.035, "Service and\ninterface", ORANGE),
    ]
    heights = {0.865: 0.115, 0.665: 0.17, 0.465: 0.17, 0.255: 0.18, 0.035: 0.19}
    for y, name, color in lanes:
        h = heights[y]
        ax.add_patch(FancyBboxPatch((0.005, y), 0.99, h, boxstyle="round,pad=0,rounding_size=0.01",
                                    fc=tint(color, 0.95), ec="none"))
        ax.text(0.055, y + h / 2, name, ha="center", va="center", fontsize=7.5, weight="bold", color=color)

    # Data lane
    box(ax, 0.13, 0.875, 0.25, 0.095, "download_data.py",
        "explicit Yahoo Finance call only", BLUE, body_size=6.5)
    box(ax, 0.47, 0.875, 0.30, 0.095, "stock_prices.parquet (frozen)",
        "1,255 days x 10 adjusted closes", BLUE, body_size=6.5)
    arrow(ax, (0.38, 0.922), (0.47, 0.922), label="validate, save,\nround-trip check", label_offset=(0, 0.004), fontsize=5.8)
    ax.text(0.80, 0.922, "no network\nbelow this line", fontsize=6.2, color=RED, va="center", style="italic")

    # Baseline lane
    y = 0.68
    items = [("data_loader", "schema, dates,\nticker order"), ("returns", "simple returns,\nmu and Sigma x252"),
             ("optimizer (SLSQP)", "GMV, Max Sharpe,\ntarget-return frontier"),
             ("pipeline", "run_mpt_analysis()\n-> JSON contract")]
    xs = [0.13, 0.33, 0.53, 0.76]
    ws = [0.17, 0.17, 0.20, 0.21]
    for (t, b), x, w in zip(items, xs, ws):
        box(ax, x, y, w, 0.14, t, b, BLUE, body_size=6.5)
    for i in range(3):
        arrow(ax, (xs[i] + ws[i], y + 0.07), (xs[i + 1], y + 0.07))
    arrow(ax, (0.62, 0.875), (0.215, 0.82), rad=0.0, color=MUTED)

    # Decision lane
    y = 0.48
    items = [("profiles", "low / medium / high\nfrom frontier points"),
             ("preferences", "conservative, balanced,\ngrowth buckets"),
             ("allocation + formatting", "exact Decimal targets,\nlargest-remainder display")]
    xs = [0.13, 0.38, 0.65]
    ws = [0.21, 0.23, 0.27]
    for (t, b), x, w in zip(items, xs, ws):
        box(ax, x, y, w, 0.14, t, b, AQUA, body_size=6.5)
    arrow(ax, (0.865, 0.68), (0.24, 0.62), color=INK_2, label="read-only payload", label_pos=0.62,
          label_offset=(0.0, 0.005))

    # Explanation lane
    y = 0.27
    items = [("tools", "4 read-only\noperations"), ("explainer", "fact catalogue,\ndeterministic renderer"),
             ("provider", "Groq gpt-oss-20b,\n<= 2 requests"), ("guardrails", "plan, number and\nrender checks"),
             ("graph", "run_agent():\nLangGraph or\nsequential")]
    xs = [0.13, 0.29, 0.475, 0.655, 0.83]
    ws = [0.14, 0.165, 0.16, 0.155, 0.15]
    for (t, b), x, w in zip(items, xs, ws):
        box(ax, x, y, w, 0.15, t, b, VIOLET, body_size=6.5)
    for i in range(4):
        arrow(ax, (xs[i] + ws[i], y + 0.075), (xs[i + 1], y + 0.075))
    arrow(ax, (0.24, 0.48), (0.20, 0.42), color=INK_2)

    # Service lane
    y = 0.05
    box(ax, 0.13, y, 0.20, 0.16, "analytics/", "sector breakdown,\ncorrelations, in-sample\nbuy-and-hold", ORANGE, body_size=6.5)
    box(ax, 0.38, y, 0.27, 0.16, "FastAPI service (api/)",
        "18 REST routes, saved plans\n(SQLite / PostgreSQL),\nLLM rate limit, sanitised errors", ORANGE, body_size=6.5)
    box(ax, 0.70, y, 0.27, 0.16, "Next.js dashboard (gui/)",
        "7 pages: overview, portfolio,\noptimizer, allocation, plans,\nAI explainer, settings", ORANGE, body_size=6.5)
    arrow(ax, (0.33, y + 0.08), (0.38, y + 0.08))
    arrow(ax, (0.65, y + 0.08), (0.70, y + 0.08), style="<|-|>", label="HTTP/JSON", label_offset=(0, 0.004))
    arrow(ax, (0.90, 0.27), (0.56, 0.21), color=INK_2)
    save(fig, "fig2_architecture")


# ----------------------------------------------------------------------------- Figure 4
def figure4():
    fig, ax = canvas(7.0, 4.6)
    nodes = ["load_analysis", "build_profiles", "select_buckets", "fetch_news", "allocate", "explain", "guardrail"]
    x0, w, gap, y = 0.015, 0.125, 0.0148, 0.85
    for i, n in enumerate(nodes):
        color = VIOLET if n in ("explain", "guardrail") else AQUA
        box(ax, x0 + i * (w + gap), y, w, 0.09, n, color=color, title_size=7)
        if i:
            arrow(ax, (x0 + i * (w + gap) - gap, y + 0.045), (x0 + i * (w + gap), y + 0.045))
    ax.text(0.5, 0.975, "LangGraph StateGraph: START -> seven nodes -> END (identical sequential path without LangGraph)",
            ha="center", va="top", fontsize=7, color=INK_2, style="italic")
    ax.text(0.30, 0.82, "verified payload, profiles, optional buckets / news / allocation (no model involved)",
            ha="center", va="top", fontsize=6.5, color=INK_2)

    box(ax, 0.02, 0.48, 0.17, 0.19, "Fact catalogue", "profile, asset, frontier,\nallocation, bucket,\nconcept and news facts\n(Python-written)", ORANGE, body_size=6.3)
    box(ax, 0.22, 0.48, 0.19, 0.19, "Request 1: look-up", "question + 4 tool schemas,\n<= 4 tool calls,\nreasoning effort low", VIOLET, body_size=6.3)
    box(ax, 0.44, 0.48, 0.19, 0.19, "Request 2: plan", "strict JSON schema:\nstatus, fact_ids (<= 12),\noptional answer prose", VIOLET, body_size=6.3)
    box(ax, 0.66, 0.48, 0.15, 0.19, "validate_plan", "known, unique IDs;\nevery figure in the\nanswer must appear\nin the cited facts", RED, body_size=6.1)
    box(ax, 0.84, 0.48, 0.14, 0.19, "render, verify", "Python renders text;\nexact re-render\ncomparison", RED, body_size=6.1)
    for x0_, x1_ in ((0.19, 0.22), (0.41, 0.44), (0.63, 0.66), (0.81, 0.84)):
        arrow(ax, (x0_, 0.575), (x1_, 0.575))
    arrow(ax, (0.105, 0.67), (0.535, 0.67), rad=-0.22, color=MUTED, ls="--")
    ax.text(0.32, 0.745, "facts sent with request 2", ha="center", va="bottom", fontsize=6.5,
            color=INK_2, style="italic")
    ax.text(0.80, 0.70, "explain + guardrail nodes in detail", ha="center", va="bottom", fontsize=6.5,
            color=VIOLET, weight="bold")

    # Outcomes
    box(ax, 0.02, 0.08, 0.30, 0.19, "Fallback (mode = fallback)",
        "missing key or dependency, rate limit,\ninvalid tool call or plan: deterministic\ndefault plan + keyword concept facts;\nnever labelled as an answer", BLUE, body_size=6.5)
    box(ax, 0.35, 0.08, 0.30, 0.19, "Prose rejected, facts kept",
        "an answer stating an unverifiable figure\nis discarded (answer_rejected);\nthe reader still sees the\nverified facts the model cited", YELLOW, body_size=6.5)
    box(ax, 0.68, 0.08, 0.30, 0.19, "Answered (mode = llm)",
        "model prose that passed the number\ncheck + rendered cited facts\n+ provenance, warnings, disclaimer;\nquestion_answered = true", GREEN, body_size=6.5)
    arrow(ax, (0.50, 0.48), (0.20, 0.27), color=BLUE, ls="--")
    ax.text(0.33, 0.40, "provider error", fontsize=6.5, color=INK_2, style="italic", ha="center")
    arrow(ax, (0.72, 0.48), (0.53, 0.27), color=YELLOW)
    arrow(ax, (0.91, 0.48), (0.85, 0.27), color=GREEN)
    ax.text(0.5, 0.015, "Unsupported questions (forecasts, unknown tickers, personal advice) return status = unsupported "
            "with the general comparison.", ha="center", va="bottom", fontsize=6.5, color=INK_2, style="italic")
    save(fig, "fig4_grounded_workflow")


if __name__ == "__main__":
    set_style()
    figure1()
    figure2()
    figure4()
    print("ok")
