"""LaTeX tables for the paper, read only from results/summary.json.

    python -m experiments.robust_claims.make_tables
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUMMARY = HERE / "results" / "summary.json"
TAB = HERE.parents[1] / "conference_research" / "springer_paper" / "tables"

KIND_TEXT = {
    "largest_holding": "$i$ is the largest holding of $p$", "holds": "$p$ holds $\\geq1\\%$ in $i$",
    "excludes": "$p$ holds $<1\\%$ in $i$", "concentrated": "$p$ has a weight $\\geq40\\%$",
    "diversified": "all weights of $p$ $<40\\%$", "less_volatile": "$\\sigma_p<\\sigma_q$",
    "largest_risk_contributor": "$i$ is the largest risk contributor to $p$",
    "below_least_volatile": "$\\sigma_{\\mathrm{GMV}}<\\min_i\\sigma_i$", "asset_less_volatile": "$\\sigma_i<\\sigma_j$",
    "higher_return": "$\\mu_p>\\mu_q$", "higher_sharpe": "$S_p>S_q$", "beats_risk_free": "$\\mu_p>r_f$",
    "trails_risk_free": "$\\mu_p<r_f$", "asset_higher_return": "$\\mu_i>\\mu_j$",
}
ORDER = ["largest_holding", "holds", "excludes", "concentrated", "diversified", "less_volatile",
         "largest_risk_contributor", "below_least_volatile", "asset_less_volatile", "higher_return",
         "higher_sharpe", "beats_risk_free", "trails_risk_free", "asset_higher_return"]
SCORER_TEXT = {"GROUNDED": "Truth only (state all)", "BASERATE": "Group base rate",
               "SB21": "Pipeline bootstrap, raw support", "SB21+ISO": "\\textbf{Pipeline bootstrap (L=21) + iso.}",
               "SB5+ISO": "Pipeline bootstrap (L=5) + iso.", "SB63+ISO": "Pipeline bootstrap (L=63) + iso.",
               "IID+ISO": "i.i.d.\\ bootstrap + iso.", "GAUSS+ISO": "Gaussian bootstrap + iso.",
               "SB21FIX+ISO": "Fixed weights (no re-opt.) + iso.", "HALVES+ISO": "Half-split check + iso."}
GROUP_TEXT = {"allocation/portfolio": "Allocation", "risk/portfolio": "Risk, portfolios",
              "risk/asset": "Risk, asset pairs", "return/portfolio": "Return, portfolios",
              "return/asset": "Return, asset pairs"}


def f3(x):
    return "--" if x is None else f"{x:.3f}"


def pct(x):
    return "--" if x is None else f"{100 * x:.1f}"


def kinds_table(s: dict) -> str:
    rows = {r["kind"]: r for r in s["ff10_main"]["kinds_h126"]}
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Claim templates and their behaviour in the test period (10 industries, 2000--2025, "
             r"$H=126$ days). Support is the raw pipeline-bootstrap support (Eq.~\ref{eq:support}); validity is the "
             r"share of claims that persisted (allocation) or were realised (risk, return); AUROC measures how well "
             r"support separates valid from invalid claims within the template.}",
             r"\label{tab:kinds}", r"\setlength{\tabcolsep}{4pt}", r"\small",
             r"\begin{tabular}{@{}llrrrr@{}}", r"\toprule",
             r"Family & Claim (true in sample) & $n$ & Support & Valid (\%) & AUROC \\", r"\midrule"]
    family = None
    for kind in ORDER:
        r = rows[kind]
        fam = r["family"].capitalize() if r["family"] != family else ""
        if family is not None and r["family"] != family:
            lines.append(r"\addlinespace[2pt]")
        family = r["family"]
        lines.append(f"{fam} & {KIND_TEXT[kind]} & {r['n']:,} & {r['mean_support']:.2f} & {pct(r['valid_rate'])} & "
                     f"{f3(r['auroc'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def main_table(s: dict) -> str:
    t = s["ff10_main"]["h126"]
    pooled, inf = t["pooled"], t["inference"]
    shown = ("GROUNDED", "BASERATE", "SB21", "SB5+ISO", "SB63+ISO", "IID+ISO", "GAUSS+ISO", "SB21FIX+ISO", "HALVES+ISO")
    ns = [SCORER_TEXT[k].replace("\\textbf{", "").replace("}", "") for k in shown if inf[k]["dm"]["p_value"] >= 0.05]
    dm_text = ("all differences have Diebold--Mariano $p<0.05$" if not ns else
               "all differences have Diebold--Mariano $p<0.05$ except " + "; ".join(n.rstrip(".") for n in ns))
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Forecasting out-of-sample claim validity, test period ("
             + f"{t['n_test']:,} claims on {t['test_dates']} dates"
             + r"). Lower is better for Brier, log loss, ECE and AURC (area under the risk--coverage curve). "
             r"$\Delta$Brier is the scorer's Brier minus the proposed scorer's (bold; positive = worse), with a 95\% "
             r"interval from resampling dates; " + dm_text + r". ``iso.'' denotes isotonic recalibration fitted on "
             r"claims whose outcomes were observed before 2000.}",
             r"\label{tab:main}", r"\setlength{\tabcolsep}{3.5pt}", r"\small",
             r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
             r"Scorer & Brier & Log loss & ECE & AUROC & AURC & $\Delta$Brier [95\% CI] \\", r"\midrule"]
    for name in ("GROUNDED", "BASERATE", "SB21", "SB21+ISO", "SB5+ISO", "SB63+ISO", "IID+ISO", "GAUSS+ISO",
                 "SB21FIX+ISO", "HALVES+ISO"):
        m = pooled[name]
        if name == "SB21+ISO":
            delta = "--"
        else:
            d = inf[name]
            delta = f"{d['brier_diff'] * -1:+.4f} [{-d['ci95'][1]:+.4f}, {-d['ci95'][0]:+.4f}]"
        lines.append(f"{SCORER_TEXT[name]} & {m['brier']:.4f} & {m['log_loss']:.3f} & {m['ece']:.3f} & "
                     f"{m['auroc']:.3f} & {m['aurc']:.3f} & {delta} \\\\")
        if name in ("BASERATE", "SB21+ISO"):
            lines.append(r"\addlinespace[2pt]")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def group_table(s: dict) -> str:
    t = s["ff10_main"]["h126"]
    g_raw, sel = t["groups"], t["selective"]["SB21+ISO"]
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Results by claim group (test period, $H=126$). Statement thresholds $\tau_G$ were chosen "
             r"on claims resolved before 2000 for 90\% precision; ``--'' means no threshold reached it there, so the group is always "
             r"qualified. Coverage is the share of claims stated; precision their out-of-sample validity.}",
             r"\label{tab:groups}", r"\setlength{\tabcolsep}{3.5pt}", r"\small",
             r"\begin{tabular}{@{}lrrrrrrrr@{}}", r"\toprule",
             r" & & & & \multicolumn{2}{c}{Brier} & \multicolumn{3}{c}{Selective statement} \\",
             r"\cmidrule(lr){5-6}\cmidrule(l){7-9}",
             r"Group & $n$ & Valid (\%) & AUROC & Base rate & Proposed & $\tau_G$ & Cover. (\%) & Prec. (\%) \\",
             r"\midrule"]
    for key, label in GROUP_TEXT.items():
        base, prop = g_raw["BASERATE"][key], g_raw["SB21+ISO"][key]
        sg = sel["groups"][key]
        lines.append(f"{label} & {prop['n']:,} & {pct(prop['valid_rate'])} & {f3(g_raw['SB21'][key]['auroc'])} & "
                     f"{base['brier']:.4f} & {prop['brier']:.4f} & {f3(sg['tau'])} & {pct(sg['coverage'])} & "
                     f"{pct(sg['precision'])} \\\\")
    p_all = t["pooled"]
    lines.append(r"\midrule")
    lines.append(f"All & {p_all['SB21+ISO']['n']:,} & {pct(p_all['SB21+ISO']['valid_rate'])} & "
                 f"{f3(p_all['SB21']['auroc'])} & {p_all['BASERATE']['brier']:.4f} & {p_all['SB21+ISO']['brier']:.4f}"
                 f" & & {pct(sel['coverage'])} & {pct(sel['precision'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def robustness_table(s: dict) -> str:
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Robustness of the main comparison. Each row recalibrates on its own pre-2000 claims "
             r"and evaluates on its own test claims. Coverage and precision refer to the proposed scorer's "
             r"selective statement.}",
             r"\label{tab:robust}", r"\setlength{\tabcolsep}{3.5pt}", r"\small",
             r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
             r" & & & \multicolumn{3}{c}{Brier} & & \\", r"\cmidrule(lr){4-6}",
             r"Setting & Claims & Valid (\%) & Truth only & Base rate & Proposed & Cover. (\%) & Prec. (\%) \\",
             r"\midrule"]
    m = s["ff10_main"]
    for h in ("63", "126", "252"):
        t = m["horizons"][h]
        p = t["pooled"]
        lines.append(f"10 ind., $W=504$, $H={h}$ & {p['SB21+ISO']['n']:,} & {pct(p['SB21+ISO']['valid_rate'])} & "
                     f"{p['GROUNDED']['brier']:.4f} & {p['BASERATE']['brier']:.4f} & {p['SB21+ISO']['brier']:.4f} & "
                     f"{pct(t['selective']['SB21+ISO']['coverage'])} & {pct(t['selective']['SB21+ISO']['precision'])} \\\\")
    for name, label in (("ff10_w252", "10 ind., $W=252$, $H=126$"), ("ff30_robust", "30 ind., $W=504$, $H=126$")):
        t = s[name]["h126"]
        p = t["pooled"]
        lines.append(f"{label} & {p['SB21+ISO']['n']:,} & {pct(p['SB21+ISO']['valid_rate'])} & "
                     f"{p['GROUNDED']['brier']:.4f} & {p['BASERATE']['brier']:.4f} & {p['SB21+ISO']['brier']:.4f} & "
                     f"{pct(t['selective']['SB21+ISO']['coverage'])} & {pct(t['selective']['SB21+ISO']['precision'])} \\\\")
    lines.append(r"\addlinespace[2pt]")
    for period, v in m["subperiods"].items():
        lines.append(f"Test subperiod {period.replace('-', '--').replace('2026', '2025')} & {v['n']:,} & "
                     f"{pct(v['valid_rate'])} & {v['GROUNDED']:.4f} & {v['BASERATE']:.4f} & {v['SB21+ISO']:.4f} & & \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def main() -> None:
    s = json.loads(SUMMARY.read_text())
    TAB.mkdir(parents=True, exist_ok=True)
    for name, fn in (("kinds", kinds_table), ("scorers", main_table), ("groups", group_table),
                     ("robustness", robustness_table)):
        (TAB / f"{name}.tex").write_text(fn(s) + "\n")
    print("tables written to", TAB)


if __name__ == "__main__":
    main()
