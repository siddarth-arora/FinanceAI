"""Generate the manuscript's data tables (paper/draft/tables/*.tex) from result artifacts.

    python paper/draft/experiments/make_tables.py

Sources: paper/draft/results/portfolio_results.json (this revision),
forecast/results/results.json (expected-return study) and
data/reference/tickers.json (company names and sectors). Nothing is typed by hand.
"""

from __future__ import annotations

import json
from pathlib import Path

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
OUT = DRAFT / "tables"
OUT.mkdir(exist_ok=True)

PR = json.loads((DRAFT / "results" / "portfolio_results.json").read_text())
FR = json.loads((REPO / "forecast" / "results" / "results.json").read_text())
TICKERS = list(PR["dataset"]["assets"])


def pct(x: float, d: int = 2) -> str:
    return f"{x * 100:.{d}f}"


def tex_escape(s: str) -> str:
    return s.replace("&", r"\&")


def reference() -> dict:
    return json.loads((REPO / "data" / "reference" / "tickers.json").read_text(encoding="utf-8"))["assets"]


def table1() -> None:
    ref = reference()
    lines = []
    for t in TICKERS:
        a = PR["dataset"]["assets"][t]
        info = ref.get(t, {})
        name = tex_escape(info.get("name", t))
        sector = tex_escape(info.get("sector", info.get("gics_sector", "")))
        lines.append(f"{t} & {name} & {sector} & {pct(a['ann_return'])} & {pct(a['ann_vol'])} \\\\")
    (OUT / "tab1_dataset_rows.tex").write_text("\n".join(lines) + "\n")


def table2() -> None:
    ins = PR["in_sample"]
    cols = ["Equal weight", "GMV", "Maximum Sharpe", "Profile: medium", "Profile: high"]
    rows = [
        ("Hist.\\ expected return", lambda c: pct(ins[c]["expected_return"])),
        ("Volatility", lambda c: pct(ins[c]["volatility"])),
        ("Sharpe ratio", lambda c: f"{ins[c]['sharpe']:.3f}"),
        ("$N_{\\mathrm{eff}}$", lambda c: f"{ins[c]['effective_n']:.2f}"),
        ("Holdings $>$1\\%", lambda c: str(ins[c]["holdings_over_1pct"])),
    ]
    out = [" & ".join([name] + [f(c) for c in cols]) + " \\\\" for name, f in rows]
    out.append("\\midrule")
    for t in TICKERS:
        out.append(" & ".join([t] + [pct(ins[c]["weights"][t]) for c in cols]) + " \\\\")
    (OUT / "tab2_insample_rows.tex").write_text("\n".join(out) + "\n")


def table3() -> None:
    t504 = PR["walk_forward"]["504"]["table"]
    t252 = PR["walk_forward"]["252"]["table"]
    spec = [
        ("Equal weight", "--", "EW"),
        None,
        ("GMV", "Sample", "GMV|sample"), ("GMV", "LW", "GMV|ledoit_wolf"), ("GMV", "EWMA", "GMV|ewma"),
        None,
        ("Max Sharpe", "Sample", "MaxSharpe|sample"), ("Max Sharpe", "LW", "MaxSharpe|ledoit_wolf"),
        ("Max Sharpe", "EWMA", "MaxSharpe|ewma"),
        None,
        ("Medium profile", "Sample", "Medium|sample"), ("High profile", "Sample", "High|sample"),
    ]
    out = []
    for row in spec:
        if row is None:
            out.append("\\midrule")
            continue
        name, cov, key = row
        r, r2 = t504[key], t252[key]
        p = "--" if key == "EW" else f"{r['jk_p_vs_ew']:.3f}"
        out.append(" & ".join([name, cov, pct(r["ann_return"]), pct(r["ann_vol"]), f"{r['sharpe']:.3f}",
                               f"${pct(r['max_drawdown'])}$", pct(r["cum_return"]),
                               f"{r['annual_turnover'] * 100:.0f}", f"{r['sharpe_net_25bps']:.3f}", p,
                               f"{r2['sharpe']:.3f}"]) + " \\\\")
    # Panel B: the expected-return study on the same harness (504-day sample covariance, same dates).
    out.append("\\midrule")
    out.append("\\multicolumn{11}{l}{\\emph{Panel B: maximum Sharpe with alternative expected-return "
               "inputs (sample covariance, 504-day window)}} \\\\")
    tab = FR["portfolio"]["table"]
    # The forecast study ran on another copy of the frozen snapshot (differences near 1e-7 in the
    # prices), so its shared rows agree with this rerun at the reported precision, not bit for bit.
    for a, b in (("MaxSharpe|hist_mean", "MaxSharpe|sample"), ("EW", "EW"), ("GMV", "GMV|sample")):
        assert abs(tab[a]["sharpe"] - t504[b]["sharpe"]) < 5e-4, (a, tab[a]["sharpe"], t504[b]["sharpe"])
    names = {"blend_ridge": "Ridge + hist.\\ blend", "gbt": "Gradient-boosted trees",
             "bayes_stein": "Bayes--Stein", "xs_ridge": "Cross-sectional Ridge"}
    for key, label in names.items():
        r = tab[f"MaxSharpe|{key}"]
        out.append(" & ".join([label, "Sample", pct(r["ann_return"]), pct(r["ann_vol"]), f"{r['sharpe']:.3f}",
                               f"${pct(r['max_drawdown'])}$", pct(r["cum_return"]),
                               f"{r['annual_turnover'] * 100:.0f}", f"{r['sharpe_net_25bps']:.3f}",
                               f"{r['jk_p_vs_ew']:.3f}", "--"]) + " \\\\")
    (OUT / "tab3_walkforward_rows.tex").write_text("\n".join(out) + "\n")


def numbers() -> None:
    """Values quoted in the text, written out for the evidence notes."""
    wf = PR["walk_forward"]
    keep = {
        "lw_shrinkage_mean": {w: wf[w]["lw_shrinkage_mean"] for w in wf},
        "frontier_failures": {w: wf[w]["frontier_failures"] for w in wf},
        "oos": {w: [wf[w]["oos_start"], wf[w]["oos_end"], wf[w]["oos_days"], wf[w]["rebalances"]] for w in wf},
        "net_50bps": {k: v["sharpe_net_50bps"] for k, v in wf["504"]["table"].items()},
        "weight_change_l1": {k: v["target_weight_change_l1"] for k, v in wf["504"]["table"].items()},
        "bootstrap": {n: {"p05": PR["bootstrap"][n]["p05"], "p95": PR["bootstrap"][n]["p95"],
                          "share_zero": PR["bootstrap"][n]["share_zero"],
                          "mean_l1": PR["bootstrap"][n]["mean_l1_from_full_sample"]}
                      for n in ("GMV", "MaxSharpe")},
        "risk_contribution": {n: PR["in_sample"][n]["risk_contribution"] for n in ("GMV", "Maximum Sharpe")},
        "validation": PR["validation"], "timings": PR["timings"],
        "dataset": {k: PR["dataset"][k] for k in ("start", "end", "mean_pairwise_corr", "min_corr", "max_corr",
                                                  "cond_number_sample_cov")},
        "medium_vs_ms_vol_gap": PR["medium_vs_ms_vol_gap"],
    }
    (DRAFT / "results" / "quoted_numbers.json").write_text(json.dumps(keep, indent=1))


def table_allocation(amount: str = "10000.00", currency: str = "USD", profile: str = "medium") -> None:
    """Exact targets A_i = M w_i and reconciled display amounts for one verified request."""
    import sys
    from decimal import Decimal

    sys.path.insert(0, str(REPO))
    from agent.allocation import allocate_amount
    from src.pipeline import run_mpt_analysis

    payload = run_mpt_analysis().to_dict()
    alloc = allocate_amount(amount, currency, payload, profile)
    d = alloc.to_dict()
    w = alloc.target_profile.weights
    index = alloc.target_profile.selection["frontier_index"]
    assert w == payload["efficient_frontier"][index]["weights"], "allocation weights must be the frontier weights"
    def money(x, signed=False):
        x = Decimal(0) if abs(x) < Decimal("5e-7") else x  # avoid printing -0.000000
        return f"{x:+,.6f}".replace("-", "$-$") if signed else f"{x:,.6f}"

    rows, rest_w, rest_t, rest_d = [], 0.0, Decimal(0), Decimal(0)
    for t in TICKERS:
        target = alloc.target_amounts[t]
        shown = Decimal(d["display"]["amounts"][t])
        assert target == Decimal(amount) * Decimal(str(w[t])), "target must equal M * w_i exactly"
        if w[t] >= 0.01:
            rows.append(f"{t} & {w[t] * 100:.4f} & {money(target)} & {shown:,.2f} & {money(shown - target, True)} \\\\")
        else:
            rest_w, rest_t, rest_d = rest_w + w[t], rest_t + target, rest_d + shown
    rows.append(f"Other five & {rest_w * 100:.4f} & {money(rest_t)} & {rest_d:,.2f} & {money(rest_d - rest_t, True)} \\\\")
    total_display = sum(Decimal(v) for v in d["display"]["amounts"].values())
    assert total_display == Decimal(amount), "display must reconcile to the amount"
    rows.append("\\midrule")
    rows.append(f"Total & {sum(w.values()) * 100:.4f} & {money(sum(alloc.target_amounts.values()))} & "
                f"{total_display:,.2f} & {money(total_display - sum(alloc.target_amounts.values()), True)} \\\\")
    (OUT / "tab_allocation_rows.tex").write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    table1()
    table2()
    table3()
    table_allocation()
    numbers()
    print("tables written to", OUT)
