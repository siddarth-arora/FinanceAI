# Evidence notes for the draft manuscript

These notes support `paper/draft/main.tex` and `main.pdf`. Revision 3 removed software test counts, timings and the review/stress-test counts from the paper; items below that mention them now describe supplementary evidence only (see `CHANGELOG.md`). They record where each result comes from, how to reproduce it, what changed from the earlier manuscript (`paper/main.tex`), and what still needs evidence or author confirmation before submission.

## 1. State of the code and data

| Item | Value |
| --- | --- |
| Code revision | `81aa5f715687d6a12482509fb19d2576d93f0b9b` (branch `main`, clean apart from the new `paper/draft/` folder) |
| Frozen dataset | `data/raw/stock_prices.parquet`, SHA-256 `b635446d665d90ebab419a8329813812779cbe282c91a09a053d375300e4f326` |
| Universe and period | AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, JNJ, XOM, PG; Yahoo Finance adjusted close; 4 Jan 2021 to 31 Dec 2025; 1,255 prices and 1,254 returns per stock |
| Rerun environment | Windows 11, Intel (Family 6 Model 140), 8 logical cores; Python 3.11.3, NumPy 2.4.6, pandas 3.1.2, SciPy 1.17.1, Matplotlib 3.11.2, LangGraph 1.2.25, langchain-groq 1.2.1 (`results/environment.json`) |
| Earlier run (old manuscript) | macOS, Python 3.13.2, SciPy 1.18 per `README.md` and the old manuscript; the hardware is not recorded in any artifact |

The Parquet file is git-ignored, so each machine holds its own download. The local copy differs from the one behind the old manuscript by about one part in 10^7 in the prices. Every in-sample figure agrees at the reported precision. See section 4 for where the difference is visible.

## 2. Reproduction

From the repository root with `.venv` active (agent, API and forecast requirements installed):

```bash
python paper/draft/experiments/rerun_offline.py      # results/portfolio_results.json, wf_*_weights.csv, guardrail_stress.json, environment.json
python paper/draft/experiments/make_tables.py        # tables/tab1-3 rows, results/quoted_numbers.json
python paper/draft/experiments/make_figures.py       # figures/fig1-4, fig6, figA1 (asserts curves and bootstrap match the results)
python -m benchmarks.portfolio_review --out paper/draft/results/review_benchmark_offline_all.json
python -m benchmarks.portfolio_review --split heldout --variant deterministic --out paper/draft/results/review_benchmark_offline_heldout_deterministic.json
uvicorn api.main:app --port 8000 &  python paper/draft/experiments/rerun_api_latency.py   # results/api_latency.json
node paper/draft/experiments/capture_review.cjs      # figures/fig5e_review.png (API on :8000, built dashboard on :3000)
python paper/draft/experiments/verify_claims.py      # results/claims_check.json: 60/60 quoted figures found in main.tex
python paper/draft/experiments/count_words.py        # main-text word count and cited-reference count
python -m pytest -q                                  # 558 passed
cd gui && npx vitest run                             # 22 passed
```

Compile: `cd paper/draft && tectonic -X compile main.tex` (used for this draft; Tectonic 0.15.0). `pdflatex main && bibtex main && pdflatex main && pdflatex main` should also work but was not run here, because no TeX Live installation was available.

Not rerun for this draft: the covariance study (`paper/experiments/covariance_study.py`, about 4 minutes), the forecast study (`python -m forecast.experiment`), the live LLM comparison (`paper/experiments/llm_experiments.py run`, needs `GROQ_API_KEY`) and the model-mode review benchmark (needs `GROQ_API_KEY`). Their committed artifacts are cited as they are.

## 3. Claim-to-artifact map

| Manuscript element | Source | Run |
| --- | --- | --- |
| Table 1 (dataset) | `results/portfolio_results.json` → `dataset.assets`; names and sectors from `data/reference/tickers.json` | this revision |
| Table 2 (in-sample portfolios) | `results/portfolio_results.json` → `in_sample` | this revision |
| Table 3, Panel A (walk-forward) | `results/portfolio_results.json` → `walk_forward.504.table`, Sharpe 252-day from `walk_forward.252.table` | this revision |
| Table 3, Panel B (expected-return inputs) | `forecast/results/results.json` → `portfolio.table["MaxSharpe|…"]` | committed forecast run; shared rows agree with this revision to 3 decimals |
| Table 4 (live LLM comparison; single panel since revision 3) | `paper/results/llm_scores.json`, `llm_raw_outputs.json`, `llm_manual_annotation.json` | earlier run, `openai/gpt-oss-20b`, before 5 Dec 2026 (commit `67eeb0d`); exact date not in the artifact |
| `SUPPLEMENTARY_EVALUATION.md` S1 (fault injection; former Table 4 Panel B) | `results/guardrail_stress.json` | this revision; identical counts to `paper/results/guardrail_stress.json` |
| `SUPPLEMENTARY_EVALUATION.md` S2.1 (former Table 4 Panel C rows 1–2) | `results/review_benchmark_offline_all.json`, `review_benchmark_offline_heldout_deterministic.json` | this revision |
| `SUPPLEMENTARY_EVALUATION.md` S2.2 (former Table 4 Panel C rows 3–4) | `README.md`, "Benchmark" (results dated 2026-12-07, scoring-v1.1, `openai/gpt-oss-120b`) | **no artifact in the repository** |
| Table 5 (allocation request) | `tables/tab_allocation_rows.tex`, generated by `make_tables.py` from `agent.allocation.allocate_amount`, with asserts that each target equals M·wᵢ and the display sums to M | this revision |
| Table 6 (numerical consistency; timing and test-count rows removed in revision 3) | `results/portfolio_results.json` → `validation`, `timings`; `results/api_latency.json`; review latency from the benchmark JSON; LLM latency from `llm_scores.json`; test counts from this session's pytest and vitest runs | this revision, except LLM latency |
| Table 7 (capability comparison) | Sources in section 7 below; entries are documented capabilities only | accessed 11 Dec 2026 |
| Section 4.2 covariance analysis | `results/covariance_matrix.csv` (written by `make_covariance_heatmap.py` from `run_mpt_analysis().annual_covariance`) | this revision |
| Table B1 (environment sensitivity) | earlier: `paper/results/portfolio_results.json`; this revision: `results/portfolio_results.json` | both |
| Appendix A text (covariance study) | `paper/results/covariance_study.md`, `covariance_study.json`, `covariance_verification.json` | committed run (commits `153e387`, `8ed1417`) |
| Appendix A text (forecast study) | `forecast/FINDINGS.md`, `forecast/results/RESULTS.md`, `results.json` | committed run (commit `1826298`) |
| Allocation example (10,000 USD, medium) | `agent.allocation.allocate_amount` on the local snapshot | this revision |
| Fact catalogue size (130), API operations (19) | `build_facts` in `paper/experiments/llm_experiments.py`; `api.main.create_app().openapi()` | this revision |
| Every other figure quoted in the prose | `results/claims_check.json` lists 60 checked claims, their artifacts and the printed value | this revision |

### Figures

| Figure | File | Source |
| --- | --- | --- |
All figures are drawn at printed size (6.25 in wide, the heatmap 5.6 in) and included at natural size, so their 9–10 pt text is the printed size. Numbers below are the PDF figure numbers.

| Figure | File | Source |
| --- | --- | --- |
| 1 Concept | `figures/fig1_concept.pdf` | schematic, `make_figures.py` |
| 2 Architecture | `figures/fig2_architecture.pdf` | schematic of the computation and explanation paths |
| 3 Covariance heatmap | `figures/fig3_covariance_heatmap.pdf` | `make_covariance_heatmap.py` from `run_mpt_analysis().annual_covariance` |
| 4 Frontier and composition | `figures/fig4_efficient_frontier.pdf` | `run_mpt_analysis()` on the local snapshot, checked against `portfolio_results.json` |
| 5 Explanation workflows | `figures/fig5_explanation_workflows.pdf` | schematic of `agent/graph.py` and `review/graph.py` |
| 6 Walk-forward wealth and drawdown | `figures/fig6_walkforward.pdf` | recomputed by `make_figures.py`; cumulative returns asserted equal to `portfolio_results.json` |
| 7 Bootstrap weight stability | `figures/fig7_bootstrap.pdf` | recomputed by `make_figures.py`; bootstrap means asserted equal to `portfolio_results.json` |
| 8 (appendix) Estimation sensitivity | `figures/figA1_estimation_sensitivity.pdf` | `paper/results/covariance_study.json`, `forecast/results/results.json` |

No interface screenshots remain in the paper or in `figures/`.

## 4. Discrepancies found and resolved

1. **Test count.** The old manuscript reported 408 tests. This revision ran 558 Python tests (all pass) and 22 dashboard unit tests (all pass). Two review tests first failed because `langchain-groq` was missing from this machine's `.venv`; the pinned version from `agent/requirements.txt` (1.2.1) was installed and both then passed. The 7 Playwright end-to-end tests were not run.
2. **Weber et al. (2024).** The old manuscript said that explainable AI in finance "focused largely on post-hoc explanations of credit and fraud models". The publisher record and abstract say risk management, portfolio optimisation and stock-market applications are among the most studied areas. The sentence was rewritten.
3. **API size.** The old manuscript reported 18 routes; the current OpenAPI schema has 19 operations (the portfolio-review endpoint was added).
4. **Multi-agent review, covariance study and forecast study** were implemented and evaluated after the old manuscript. They are now in Methods, Results and Appendix A.
5. **Profile walk-forward results depend on the environment.** Equal weight, GMV, maximum Sharpe, Ledoit–Wolf and EWMA rows reproduce to 4 decimals. The medium and high profiles do not, because the months in which SLSQP failed near the top of the frontier differ: 504-day failures moved from 2024-03-08, 2024-10-08, 2025-05-12 to 2024-03-08, 2024-07-10, 2025-06-11, 2025-12-10, and 252-day failures from 2 to 3. Medium-profile Sharpe changed from 1.450 to 1.410 (504-day) and from 1.301 to 1.504 (252-day). The paper reports this revision's values and shows both runs in Table B1. No conclusion changes.
6. **Low-profile INR example.** With the local snapshot, JNJ receives 1,78,276.39 INR and PG 1,45,933.17 INR (old manuscript: 1,78,276.04 and 1,45,933.34). The medium-profile USD example is unchanged.
7. **Validation values.** The maximum target-return error is now 7.5e-14 (old 1.3e-14) and the recomputation error is 0 (old 5.6e-17). Both remain far inside the 1e-8 tolerance.
8. **Timings** were remeasured on this Windows machine. They are about four times slower than the old manuscript's Apple M5 figures (pipeline 294 ms against 74 ms). Every timing in Table 5 comes from one machine, except the LLM latency, which comes from the live run.
9. **Turnover** in Table 3 is now annual one-way turnover (the old table showed the mean per rebalance), so it can be compared directly with the forecast study's table.
10. **Forecast study harness.** Its medium-profile row (`Medium|hist_mean` Sharpe 1.320) differs from both walk-forward runs, so the paper uses only its maximum-Sharpe rows. Its maximum-Sharpe historical-mean Sharpe (1.428178415) matches this revision to 8 decimals.
11. **Annotation.** The old manuscript implied the authors annotated the LLM outputs. The artifact does not say who did, and its note asks the authors to recheck. The paper now says "a single annotator" and reports that no inter-rater agreement was measured.
12. **References.** These were reduced from 50 cited entries to 47 distinct cited works, and several were added (Bayes–Stein, QLIKE, Diebold–Mariano, LLM hallucination in finance, FinMem, TradingAgents, Chain-of-Verification, Welch–Goyal, LangGraph). Removed as peripheral: Black–Litterman, Clarke et al., DeMiguel et al. norms, Fischer–Krauss, Heaton et al., Jiang et al., Kirby–Ostdiek, Kan–Zhou, Ledoit–Wolf 2003, Goldfarb–Iyengar, López de Prado, Toolformer, Li et al. survey, ALCE, Zhang et al.; Kelly et al., Ledoit–Wolf 2017, Harvey et al., Holm and the Ledoit–Wolf 2011 variance test were added and then cut to stay near the target. Unused entries remain in `references.bib`; `unsrtnat` prints only cited ones.
13. **Word count.** The main text (Introduction to Conclusion, without floats or display math) is about 6,400 words by `count_words.py`. The abstract is 248 words. Section lengths are within or close to the writing-notes ranges.

### Citation verification

Checked against publisher, ACL Anthology, RePEc or arXiv records during drafting: Kang & Liu 2023 (arXiv 2311.15548), FinMem (arXiv 2311.13743; the AAAI symposium page numbers could not be confirmed, so the arXiv version is cited), TradingAgents (arXiv 2412.20138), Chain-of-Verification (Findings of ACL 2024, pp. 3563–3578), Ko & Lee 2024 (FRL 64, 105433), Pelster & Val 2024 (FRL 59, 104786), Weber et al. 2024 (MRQ 74(2), 867–907), the gpt-oss model card (arXiv 2508.10925) and Ledoit & Wolf 2011 (Wilmott 55, 86–89; later removed). The remaining entries are standard references whose bibliographic details were carried over from the old manuscript; authors should spot-check DOIs before submission.

## 5. Outstanding evidence and submission blockers

**Must resolve before submission**

- Author names, affiliations, corresponding e-mail and ORCIDs are placeholders.
- The target venue and template are not specified. The draft uses the old manuscript's `article` style.
- Venue-specific declarations need author confirmation: the AI-use statement (a placeholder is in the PDF), funding, competing interests, data and code availability, and ethics for any user study.
- The model-mode review benchmark (`gpt-oss-120b`, dev 10/10, held-out 19/30) is reported only in `README.md`. Re-run `python -m benchmarks.portfolio_review --mode model --allow-provider-calls --split heldout --no-explain-baseline --pause 3` and archive the JSON with the paper, or drop Panel C rows 3–4.
- The live LLM comparison has no run timestamp in its artifact. It is a single run with a single annotator. Record the date and consider a second annotator.

**Evidence gaps (stated as limitations in the paper)**

- No index benchmark (for example the S&P 500). The writing notes rate this "High"; it needs a separately downloaded, verified total-return series for the same dates.
- No user study, so the paper makes no claim about investor comprehension.
- Live news was not evaluated. The review benchmark uses fixture news only, and Alpaca's content-use terms are marked unverified in `README.md`.
- The covariance-study and forecast-study round-2 results are not clean held-out results (round 2 was designed after round 1 on the same months). The paper says so.
- Dashboard panels (a)–(d) come from the earlier run. Panel (d) needs a Groq key to recapture. Panel (e) was captured with no model configured.
- Profile walk-forward results are solver-sensitive (section 4, item 5). A fallback solver would remove this.
- The Parquet snapshot is not distributed with the repository. A data-availability statement should explain how to regenerate it (`python -m src.download_data`) and that a fresh download may differ slightly.

## 6. Files in this folder

| Path | Contents |
| --- | --- |
| `main.tex`, `main.pdf` | Manuscript source and compiled PDF (23 pages) |
| `references.bib` | Bibliography (only cited entries are printed) |
| `figures/` | All figures used (PDF vectors for data and schematics, PNG screenshots) |
| `tables/` | Table rows generated from the artifacts |
| `results/` | Rerun artifacts, environment record, claim check, benchmark JSON, API latency, run log |
| `experiments/` | Scripts that regenerate `results/`, `tables/` and `figures/`, plus the word counter and claim checker |

## 7. Comparison sources (Table 7, Section 6.6), accessed 11 December 2026

| System | Source read | What it supports |
| --- | --- | --- |
| Portfolio Visualizer | Official pages `portfoliovisualizer.com/optimize-portfolio` and `/efficient-frontier`, read in full | MVO (max Sharpe, min volatility), CVaR, risk parity, Black–Litterman; per-asset and group weight limits; historical or user-supplied inputs; page warns results do not predict out-of-sample performance; no AI features stated |
| IBM | Search-engine summaries of IBM Cloud's Portfolio Optimization API reference and a 2017 methodology PDF (the API page itself returned an error when fetched) | CPLEX-based risk–reward optimisation service; current availability not confirmed. No IBM product named "FinanceAI" or "Finance AI" was found |
| Bloomberg | Press release on AI Portfolio Commentary in PORT Enterprise (23 Sep 2025), via search results and trade-press coverage; the press page returned HTTP 403 when fetched directly | AI commentary combining performance attribution with news coverage; PORT optimiser exists, method not described |
| BlackRock | Official Aladdin blog "The AI-Enabled Advisor", read in full | Auto Commentary drafts by generative models from Aladdin data and analytics; advisors review, edit and approve; guardrails "reduced" hallucination risk; not predictive or advice; no source attribution stated |
| Morningstar | WealthManagement.com article (search result) | AI assistant in Direct Advisory Suite replacing the Mo chatbot; used in Related Work only, not in Table 7, because its methodology is not documented |
| FinGPT, FinMem, TradingAgents | The published papers (arXiv records verified earlier) | LLM as analyst or trader; TradingAgents reports backtested returns and has open code |

"N/D" in Table 7 means the sources reviewed do not document the capability; it is not a claim that the capability is absent. The Bloomberg and IBM entries rest partly on search summaries because their pages could not be fetched; authors should confirm both against the original pages before submission.

**Name clash.** The searches found other uses of the name: FinanceAI Labs (a small London research group, financeailabs.ai) and a consumer app called FinanceAI listed on Product Hunt (April 2025). Neither is related to this work, but authors may want to consider the name before submission.

## 8. Mathematical definitions checked against the code

Every displayed equation now has its symbols defined directly below it. Each formula was checked against the implementation (`src/returns.py`, `src/optimizer.py`, `agent/profiles.py`, `agent/allocation.py`, `agent/formatting.py`, `agent/guardrails.py`, `paper/experiments/portfolio_experiments.py` and `common.py`, `paper/experiments/covariance_study.py`, `forecast/evaluate.py`). One imprecision was corrected and nothing in the methodology changed:

- **Largest-remainder rounding (Eq. 11).** The earlier text gave quotas as 100·M·Aᵢ/ΣAⱼ. The code first clamps tiny negative targets to zero (`max(value, 0)` in `format_allocation_display`), so the quota uses Aᵢ⁺ = max(Aᵢ, 0). The equation now says so.

These were made explicit, with no change to the method: the QLIKE prediction uses the daily (non-annualised) covariance and the realised variance is the sample variance of the fixed-weight portfolio over the next 21 days. Forecast returns enter the optimiser as 12 × the 21-day forecast, an arithmetic, not compounded, conversion. The Ledoit–Wolf estimate is rescaled by n/(n−1).
