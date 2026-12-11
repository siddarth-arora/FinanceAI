"""Check every headline figure quoted in main.tex against its source artifact.

    python paper/draft/experiments/verify_claims.py

For each claim the script formats the artifact value as the text prints it and
asserts that string occurs in main.tex. It writes results/claims_check.json,
which evidence_notes.md summarises. Claims that rest on the README (model-mode
review benchmark) are listed separately because no result file exists.
"""

from __future__ import annotations

import json
from pathlib import Path

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
TEX = (DRAFT / "main.tex").read_text(encoding="utf-8")


def load(path: str) -> dict:
    return json.loads((REPO / path).read_text(encoding="utf-8"))


PR = load("paper/draft/results/portfolio_results.json")
ST = load("paper/draft/results/guardrail_stress.json")
BM = load("paper/draft/results/review_benchmark_offline_all.json")["summary"]["by_variant"]
LAT = load("paper/draft/results/api_latency.json")
LS = load("paper/results/llm_scores.json")
CS = load("paper/results/covariance_study.json")
FR = load("forecast/results/results.json")
ENV = load("paper/draft/results/environment.json")

ins, wf504, wf252 = PR["in_sample"], PR["walk_forward"]["504"], PR["walk_forward"]["252"]
t504, t252 = wf504["table"], wf252["table"]
pct = lambda x, d=2: f"{x * 100:.{d}f}"  # noqa: E731

G = [r["G"] for r in LS]
U0 = [r["U0"] for r in LS]
U1 = [r["U1"] for r in LS]
cs_gmv = CS["settings"]["primary"]["results"]

claims = [
    # (description, artifact, value as printed in the text)
    ("GMV in-sample volatility", "paper/draft/results/portfolio_results.json", pct(ins["GMV"]["volatility"])),
    ("GMV historical expected return", "portfolio_results.json", pct(ins["GMV"]["expected_return"])),
    ("GMV Sharpe", "portfolio_results.json", f"{ins['GMV']['sharpe']:.2f}"),
    ("GMV effective N", "portfolio_results.json", f"{ins['GMV']['effective_n']:.2f}"),
    ("Max Sharpe return", "portfolio_results.json", pct(ins["Maximum Sharpe"]["expected_return"])),
    ("Max Sharpe volatility", "portfolio_results.json", pct(ins["Maximum Sharpe"]["volatility"])),
    ("Max Sharpe Sharpe", "portfolio_results.json", f"{ins['Maximum Sharpe']['sharpe']:.2f}"),
    ("Max Sharpe XOM weight", "portfolio_results.json", pct(ins["Maximum Sharpe"]["weights"]["XOM"])),
    ("NVDA variance share in Max Sharpe", "portfolio_results.json",
     pct(ins["Maximum Sharpe"]["risk_contribution"]["NVDA"], 1)),
    ("XOM variance share in Max Sharpe", "portfolio_results.json",
     pct(ins["Maximum Sharpe"]["risk_contribution"]["XOM"], 1)),
    ("Equal weight in-sample Sharpe", "portfolio_results.json", f"{ins['Equal weight']['sharpe']:.2f}"),
    ("Medium vs max Sharpe volatility gap (pp)", "portfolio_results.json", f"{PR['medium_vs_ms_vol_gap'] * 100:.2f}"),
    ("High profile NVDA weight", "portfolio_results.json", pct(ins["Profile: high"]["weights"]["NVDA"])),
    ("Mean pairwise correlation", "portfolio_results.json", f"{PR['dataset']['mean_pairwise_corr']:.2f}"),
    ("Condition number", "portfolio_results.json", f"{PR['dataset']['cond_number_sample_cov']:.1f}"),
    ("WF EW annual return", "portfolio_results.json", pct(t504["EW"]["ann_return"])),
    ("WF EW Sharpe", "portfolio_results.json", f"{t504['EW']['sharpe']:.2f}"),
    ("WF Max Sharpe Sharpe", "portfolio_results.json", f"{t504['MaxSharpe|sample']['sharpe']:.2f}"),
    ("WF Max Sharpe p vs EW", "portfolio_results.json", f"{t504['MaxSharpe|sample']['jk_p_vs_ew']:.2f}"),
    ("WF GMV volatility", "portfolio_results.json", pct(t504["GMV|sample"]["ann_vol"])),
    ("WF GMV return", "portfolio_results.json", pct(t504["GMV|sample"]["ann_return"])),
    ("WF GMV p vs EW", "portfolio_results.json", f"{t504['GMV|sample']['jk_p_vs_ew']:.3f}"),
    ("WF High annual return", "portfolio_results.json", pct(t504["High|sample"]["ann_return"])),
    ("WF High Sharpe", "portfolio_results.json", f"{t504['High|sample']['sharpe']:.2f}"),
    ("WF High max drawdown", "portfolio_results.json", pct(-t504["High|sample"]["max_drawdown"], 1)),
    ("WF Max Sharpe Sharpe at 50 bp", "portfolio_results.json", f"{t504['MaxSharpe|sample']['sharpe_net_50bps']:.2f}"),
    ("WF EW Sharpe at 50 bp", "portfolio_results.json", f"{t504['EW']['sharpe_net_50bps']:.2f}"),
    ("LW mean shrinkage (504)", "portfolio_results.json", f"{wf504['lw_shrinkage_mean'] * 100:.1f}"),
    ("GMV EWMA annual turnover", "portfolio_results.json", f"{t504['GMV|ewma']['annual_turnover'] * 100:.0f}"),
    ("Max Sharpe EWMA drawdown", "portfolio_results.json", pct(-t504["MaxSharpe|ewma"]["max_drawdown"], 1)),
    ("Frontier failures (504)", "portfolio_results.json", f"{len(wf504['frontier_failures'])} of 36"),
    ("Frontier failures (252)", "portfolio_results.json", f"{len(wf252['frontier_failures'])} of 36"),
    ("Medium Sharpe 504 (this revision)", "portfolio_results.json", f"{t504['Medium|sample']['sharpe']:.3f}"),
    ("Medium Sharpe 252 (this revision)", "portfolio_results.json", f"{t252['Medium|sample']['sharpe']:.3f}"),
    ("Bootstrap GMV mean L1", "portfolio_results.json", f"{PR['bootstrap']['GMV']['mean_l1_from_full_sample']:.2f}"),
    ("Bootstrap Max Sharpe mean L1", "portfolio_results.json",
     f"{PR['bootstrap']['MaxSharpe']['mean_l1_from_full_sample']:.2f}"),
    ("Bootstrap JNJ GMV 95th pct", "portfolio_results.json", pct(PR["bootstrap"]["GMV"]["p95"]["JNJ"], 1)),
    ("Bootstrap XOM Max Sharpe 95th pct", "portfolio_results.json", pct(PR["bootstrap"]["MaxSharpe"]["p95"]["XOM"], 1)),
    ("Weight-sum error", "portfolio_results.json", f"{PR['validation']['max_abs_weight_sum_error']:.1e}".replace("e-16", "")),
    ("Max display minus target", "portfolio_results.json",
     f"{float(PR['validation']['allocation_max_display_minus_target']):.4f}"),
    ("Pipeline mean time (ms)", "portfolio_results.json", f"{PR['timings']['pipeline_mean_s'] * 1000:.0f}"),
    ("Frontier mean time (ms)", "portfolio_results.json", f"{PR['timings']['frontier_50_mean_ms']:.0f}"),
    ("Walk-forward elapsed (s)", "portfolio_results.json", f"{wf504['elapsed_s']:.1f}"),
    ("Stress: answer figure faults", "paper/draft/results/guardrail_stress.json",
     str(sum(ST[k]["rejected"] for k in ("fabricated_figure", "borrowed_uncited_figure", "rounded_figure")))),
    ("Stress: valid answers accepted", "guardrail_stress.json",
     str(ST["valid_answer_cited_figure (should accept)"]["trials"])),
    ("Review offline full: passed", "paper/draft/results/review_benchmark_offline_all.json",
     f"{BM['full']['all']['passed']['count']}/40"),
    ("Review offline full: precision", "review_benchmark_offline_all.json",
     f"{BM['full']['all']['evidence_precision']['count']}/{BM['full']['all']['evidence_precision']['of']}"),
    ("Review offline full: fallbacks", "review_benchmark_offline_all.json",
     f"{BM['full']['all']['fallback_rate']['count']}/{BM['full']['all']['fallback_rate']['count']} expected"),
    ("API GET /profiles median (ms)", "paper/draft/results/api_latency.json",
     f"{LAT['GET /api/profiles']['median_ms']:.1f}"),
    ("API POST /allocate median (ms)", "api_latency.json", f"{LAT['POST /api/allocate']['median_ms']:.1f}"),
    ("LLM U0 attributable", "paper/results/llm_scores.json",
     f"{sum(r['attributed'] for r in U0)} ({sum(r['attributed'] for r in U0) / sum(r['figures'] for r in U0) * 100:.1f}"),
    ("LLM U1 attributable", "llm_scores.json",
     f"{sum(r['attributed'] for r in U1)} ({sum(r['attributed'] for r in U1) / sum(r['figures'] for r in U1) * 100:.1f}"),
    ("LLM G rendered figures", "llm_scores.json", str(sum(r["rendered_figures"] for r in G))),
    ("LLM G modes in llm", "llm_scores.json", f"{sum(r['mode'] == 'llm' for r in G)} of 15"),
    ("Covariance: sample GMV realised vol", "paper/results/covariance_study.json",
     pct(cs_gmv["sample"]["gmv"]["performance"]["test"]["ann_vol"])),
    ("Covariance: average-of-4 GMV realised vol", "covariance_study.json",
     pct(cs_gmv["average_1to4"]["gmv"]["performance"]["test"]["ann_vol"])),
    ("Forecast: XS Ridge rank-IC p", "forecast/results/results.json", f"{FR['ic_permutation_p']['xs_ridge']:.3f}"),
    ("Forecast: Bayes-Stein Max Sharpe", "results.json", f"{FR['portfolio']['table']['MaxSharpe|bayes_stein']['sharpe']:.2f}"),
    ("Forecast: XS Ridge Max Sharpe", "results.json", f"{FR['portfolio']['table']['MaxSharpe|xs_ridge']['sharpe']:.2f}"),
    ("Dataset hash prefix", "paper/draft/results/environment.json", ENV["dataset_sha256"][:8]),
]

rows, missing = [], []
for desc, src, text in claims:
    found = text in TEX
    rows.append({"claim": desc, "artifact": src, "printed": text, "in_main_tex": found})
    if not found:
        missing.append((desc, text))

readme_only = [
    "Review benchmark, gpt-oss-120b development 10/10 and held-out 19/30, 0 gate violations, status 23/30, "
    "fallbacks 6/30, fact recall 93%, citation precision 77%, latency p50 2.8 s / p95 5.4 s, failure breakdown "
    "(README.md, 'Benchmark', results dated 2026-12-07); the per-case JSON is git-ignored and absent.",
]
(DRAFT / "results" / "claims_check.json").write_text(json.dumps({"checked": rows, "readme_only": readme_only},
                                                                indent=1))
print(f"{len(rows) - len(missing)}/{len(rows)} claims found in main.tex")
for desc, text in missing:
    print("NOT FOUND:", desc, repr(text))
