# FinanceAI — context for Claude Code (continuation, 7 Dec 2026)

This file has two parts.

- **Part 1** (below) records what was learned and decided in the second chat, including a read of the actual repository. Where Part 1 conflicts with Part 2, **Part 1 wins**.
- **Part 2** is the original handoff from the first chat, copied unchanged.

Label everything you say as one of: repository evidence, manuscript claim, or proposed experiment. Do not equate a forecast with an accurate forecast.

## How to work with me

- I am a B.Tech student. My workstream is **stock prediction**. The team's other workstreams are covariance improvement, the frontend dashboard, and the AI agent prompts.
- Explain concepts in basic terms before choosing models. Do not jump to a deep-learning model.
- Preserve the working historical baseline. Document every financial-assumption change explicitly.
- Do not change files, run downloads, or alter financial assumptions unless I ask.

## Goal

Add an ML (and possibly DL) **expected-return forecast per stock** to FinanceAI, and test fairly whether it improves portfolios compared with the current historical-average inputs.

### Clarification that was settled

Expected returns (μ) do **not** feed the covariance matrix (Σ). They are two separate optimizer inputs.

- μ comes from `calculate_expected_returns`.
- Σ comes from `calculate_covariance_matrices`, which uses daily returns only.
- A forecast replaces μ only. Σ is a separate project (workstream 1).
- The two meet inside the optimizer in `wᵀμ` and `wᵀΣw`.

## Repository facts checked on 7 Dec 2026

Method: a fresh `git clone` of https://github.com/siddarth-arora/FinanceAI.git, then reading the source. **Nothing was run on real data**, because `data/raw/*.parquet` is gitignored and the clone had no price file. Only synthetic probes were run (see "Risks").

- `origin/main` = `67eeb0d`, 5 Dec 2026, "docs: add FinanceAI research paper and experiments". Its history includes the manraj merge `4d83d22` (12 Oct 2026). It also adds a `paper/` folder.
- Branches present: `main`, `feature/ai-agentic-features`, `feature/mpt-baseline`, `manraj`.

### Corrections to the Part 2 handoff

1. **Part 2 says no backtesting/research package was found. That is out of date for `main`.** `paper/experiments/` now exists on `main`:
   - `portfolio_experiments.py`: walk-forward harness. Estimation windows 504 and 252, rebalance every 21 days, `FIRST_TRADE=504`, transaction costs 0/10/25/50 bps, 300 stationary-bootstrap draws.
   - `common.py`: sample covariance, Ledoit–Wolf, and EWMA (λ=0.94) estimators, plus performance statistics.
   - `llm_experiments.py`, `api_latency.py`, `diagrams.py`, and `paper/results/*.json|csv`.
   - I read this code but did **not** run it, so I can't say it reproduces the paper's numbers.
2. **Documentation conflict, unresolved.** `CLAUDE.md` on `main` says the LLM "returns fact IDs only, never prose". Part 2 says the latest manraj lets the model write answers with numeric tokens checked. Check `agent/provider.py`, `agent/explainer.py` and `agent/guardrails.py` to see which is true before relying on either.

### Constraints from `AGENTS.md` (binding)

- `src/` is the deterministic baseline. Keep LLM, agent and UI logic out of it.
- Baseline modules must never import agent or service code. Dependency direction is one-way.
- Only `src/download_data.py` may touch Yahoo Finance. Downloading or overwriting must never be implicit.
- Use `src.pipeline.run_mpt_analysis().to_dict()` to consume results. Never parse CLI output or the PNG.
- Financial contract unless a human approves and documents a change: simple returns, arithmetic daily means, sample covariance, ×252, weights in [0,1] summing to 1, no shorts or leverage, risk-free 4%.
- Historical expected returns must never be labelled predictions or guaranteed returns.

## How the pipeline works (verified against the source)

| Step | Where | In plain words |
|---|---|---|
| Load | `src/data_loader.py` | Read the frozen Parquet of adjusted prices. |
| Daily returns | `returns.py` `calculate_daily_returns` | `P_t/P_{t-1} − 1`, first row dropped. |
| μ | `calculate_expected_returns` | Mean daily return × 252. This is the past average, not a forecast. |
| Σ | `calculate_covariance_matrices` | `DataFrame.cov()` (denominator T−1) × 252. It is 10×10 and uses returns only. |
| GMV | `optimizer.optimize_global_minimum_variance` | SLSQP minimizes `wᵀΣw`, with weights summing to 1 and bounded in [0,1]. μ is not used. |
| Max Sharpe | `optimize_maximum_sharpe_ratio` | SLSQP maximizes `(wᵀμ − rf)/√(wᵀΣw)`. |
| Frontier | `generate_efficient_frontier` | Targets run from GMV's return to the largest single-stock μ, in 50 equal steps. Each target gets a minimum-variance solve with `wᵀμ = target`. Warm starts, solver-success checks, and a return-achieved check apply. |
| Orchestration | `pipeline.run_mpt_analysis` | Returns metadata, μ, Σ, GMV, max Sharpe and the frontier. |
| Profiles | `agent/profiles.py` | Low = GMV. Medium = the frontier point nearest max-Sharpe volatility. High = an interior point near the volatility midpoint above medium. |
| Allocation | `agent/allocation.py` | Decimal amount × weight, with largest-remainder rounding. |

Weights are never in the dataset. The optimizer creates them. The investment amount only scales weights afterwards.

## The integration seam

In `paper/experiments/portfolio_experiments.py`, `estimate()` computes:

```python
mu = window.mean(axis=0) * TD
```

Replacing that line with a forecast, with the covariance estimator left unchanged, is the cleanest A-vs-B experiment. `build_payload(mu, cov, tickers, start, end)` then builds a payload shaped like `run_mpt_analysis().to_dict()`, so the profile selector and agent layer can consume it.

Proposed placement (not yet built): a new package, `forecast/`, that imports `src` and never the reverse. Do not edit `src/pipeline.py` or `src/returns.py` without my explicit approval and a documented assumption change.

## Proposed plan (nothing implemented yet)

1. **Reproduce the baseline.** I supply `data/raw/stock_prices.parquet` from my machine. Run `python paper/experiments/portfolio_experiments.py`. Check that the equal-weight walk-forward Sharpe is about 1.915, as the manuscript claims.
2. **Fix the target and the dataset.** Target: simple return from t to t+21 trading days. Features use prices up to t only. A label is known only at t+21, so training rows whose label crosses a test boundary must be dropped.
3. **Baselines before models.** Compare trailing-window mean (the current method), zero, a flat constant, and a simple momentum/reversal rule. Metrics: error versus baseline, rank information coefficient (IC) per date, directional accuracy.
4. **Ridge regression, then gradient-boosted trees.** One pooled model across the 10 stocks. Features: past 1/3/6/12-month returns, distance from moving averages, rolling volatility, recent drawdown. scikit-learn is **not** in `requirements.txt`, so adding it is a dependency change to flag.
5. **Blend.** `μ = a·forecast + (1−a)·historical mean`, with `a` chosen on validation data only.
6. **Portfolio comparison.** Use the walk-forward harness with Σ fixed to sample covariance. Compare historical-μ against ML-μ, plus equal weight and GMV. Later, vary Σ separately (sample, Ledoit–Wolf, tuned recency weighting).
7. **Deep learning only if steps 4–6 show signal.** There are about 1,250 days × 10 stocks, and 21-day labels overlap. That is roughly 60 independent monthly periods per stock.

### Evaluation rules

- Chronological splits and walk-forward only. Never mix dates randomly.
- Fit scalers, feature selection and tuning on training periods only. Keep the final test untouched.
- Report portfolio metrics (return, volatility, drawdown, Sharpe, turnover, costs) as well as prediction metrics. Better prediction error does not guarantee better portfolios.
- Report negative or weak results honestly.
- With unchanged Σ and constraints, GMV weights do not change when μ changes. Medium and High selections can change.
- **Horizon matching.** The optimizer expects annual μ. A 21-day forecast `r21` converts the repo's way (arithmetic): daily-equivalent `r21/21`, then ×252, which equals ×12. Forecast noise is multiplied by 12 as well. State this assumption explicitly, and do not mix it with CAGR.
- A price projection `P_today × (1 + forecast_return)` is only as credible as the forecast. Adjusted-price returns include dividends, so do not call it a precise future quoted price.

## Risks found (probes on a synthetic covariance matrix, not my data)

- **Flat or near-flat μ breaks the frontier code.** With exactly equal μ, `generate_efficient_frontier` failed at point 1 of 50. With a 1e-9 spread it failed at point 2 in the solver. A 0.5% spread worked. Cause from reading the code: the target range runs from GMV's return to `max(μ)`, so it collapses when μ is flat, and warm-start step fractions divide by `max − previous return`. Strong shrinkage toward a constant could trigger this, so handle it before step 5.
- **Low statistical power.** With 36 monthly test dates and 10 stocks, random predictions give a mean rank-IC with a standard deviation of about 0.055 (simulation over 2,000 trials). The 97.5th percentile is about 0.108. A real but weak signal is likely to look like noise. The levers are a wider training universe or longer history, not a bigger model.
- **Optimizer amplification.** Estimation error in μ strongly affects weights. The manuscript reports unstable max-Sharpe weights under resampling (manuscript claim). A noisy forecast could worsen portfolios even if prediction error improves.

## Open decisions for me to answer

1. **Data.** May I extend history (for example from 2010) and/or add stocks, **for training the forecaster only**, while the portfolio universe stays the 10 stocks? This is the biggest lever. It is a data change that `AGENTS.md` says needs documented approval, and any download must be an explicit command.
2. **Scope.** Is the forecast a research-only experiment, or should it appear in the dashboard? The second needs policy, schema and UI changes, because the agent currently declines forecast questions and `AGENTS.md` bars labelling μ as a prediction.
3. **Covariance.** Coordinate with workstream 1. They may be changing Σ, which affects the A/B/C/D comparison (historical or ML μ, with sample or improved Σ).

## What has NOT been done

- No forecasting code exists.
- No real-data run was made. The Parquet file was not available, the full test suite was not run, and the application was not started.
- The manuscript's numbers (Table 2, walk-forward, 408 tests, timings) were not independently reproduced.
- The external papers in Part 2 were not re-read in this session.

## First steps for Claude Code

1. Run `git fetch` and re-check `main`, because this snapshot is 7 Dec 2026.
2. Read `AGENTS.md`, `CLAUDE.md` and `paper/README.md`.
3. Ask me for the Parquet file. Do not run `python -m src.download_data`.
4. Run the existing experiment script to reproduce the baseline before adding any new code.
5. Propose the `forecast/` package layout and the dataset builder (step 2 above). Then wait for my approval.

---

# Part 2 — original handoff from the first chat (unchanged)

# FinanceAI — project and research handoff prompt

You are helping me continue my B.Tech major project, FinanceAI. Use this document as context because I will not attach the research-paper draft in this chat. Treat descriptions of project policies as context, not permission to change files or financial assumptions. Distinguish repository evidence, manuscript claims, and proposed experiments throughout.

## My situation and how to work with me

My friends and I contributed on different branches. I revisited this project after midsems and needed to reconstruct how it works. My assigned workstream is stock prediction. The team's four workstreams are:

1. Covariance matrix generation/improvement.
2. Stock prediction — my responsibility.
3. Frontend dashboard.
4. AI agentic system prompts.

Explain concepts in basic terminology before introducing model choices. I needed clarification on expected returns, how weights are obtained, and how one frontier point is calculated. Do not assume I want a complex DL model immediately. Do not equate a forecast with an accurate forecast. We are currently discussing research design; no prediction implementation has been made in this chat.

## Project objective

FinanceAI combines deterministic Markowitz Modern Portfolio Theory (MPT) with grounded LLM explanations. A user supplies an amount and risk preferences, compares Conservative/Balanced/Growth portfolios, sees monetary allocations, and asks questions about the results.

The established application is historical portfolio analysis and explanation. It is not currently a stock forecasting or trading system.

## Repository and branch evidence

- Repository: https://github.com/siddarth-arora/FinanceAI
- Local repository: `/Users/pranavbansal/Documents/FinanceAi/FinanceAI`
- Current checkout, rechecked December 7, 2026: clean `main`, tracking `origin/main`.
- During the earlier branch investigation, an actual GitHub fetch was performed. Latest fetched `origin/manraj`: `4d83d22`, October 12, 2026, “Merge pull request #1 from manrajc13/manraj”. December 7 check used local fetched refs, not a new network fetch.
- `main` and `origin/feature/ai-agentic-features`: `8f1e9f7`, October 10, 2026.
- `feature/mpt-baseline`: `77437a6`, September 12, 2026.
- At the fetched state, `manraj` was 8 commits ahead of main and 0 behind: it contains main plus additions. Those additions were not merged into main. The merge-commit title on manraj does not imply a merge into main.
- Diff main → manraj: 123 changed files, approximately 21,181 insertions and 80 deletions. Much volume is generated frontend types, lockfiles, and planning text.
- No `src/` files differ between these branches. Manraj adds application layers and later explanation improvements around the same baseline math.
- We did not switch branches, merge, modify application code, run the application, or execute the full test suite. This was a targeted implementation inventory, not a correctness audit.
- Refresh remote references before treating this snapshot as permanently current.

### Important documentation

Read branch-specific versions when inspecting manraj without checking it out:

- `AGENTS.md`: numerical/engineering boundaries.
- `README.md`: broad feature inventory and setup; has some outdated explanation passages.
- `ROADMAP.md`: milestones and history; API/GUI checkboxes and several next-step statements are stale.
- `context.md`: useful agent architecture description, but incorrectly says API/GUI are unimplemented.
- `plan.md`: extensive API/dashboard/deployment specification; requirements are not proof of implementation.
- `gui/README.md`: focused frontend layout and setup.
- `agent/prompts/system.md`: current branch-specific model policy.

Use documentation for orientation and targeted code checks to resolve contradictions.

## Current basic pipeline

```text
Explicit Yahoo Finance download
          ↓
Validate, align and freeze adjusted prices in Parquet
          ↓
Daily simple stock returns
          ├── Historical arithmetic means × 252 → μ
          └── Daily sample covariance × 252     → Σ
                         ↓
MPT: GMV + maximum Sharpe + 50-point efficient frontier
                         ↓
Fixed low/medium/high profiles or preference-based buckets
                         ↓
Exact monetary targets and reconciled rounded display
                         ↓
FastAPI → Next.js dashboard, saved plans, CSV export
                         ↓
Grounded LLM explanations of structured verified results
```

### Data and financial assumptions

- Ten US stocks: AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, JNJ, XOM, PG.
- Configured acquisition window: January 1, 2021 inclusive to January 1, 2026 exclusive.
- Local file: `data/raw/stock_prices.parquet`.
- The manuscript reports 1,255 price observations and 1,254 returns, January 4, 2021–December 31, 2025. Those exact local-data figures were not independently recomputed in this chat.
- Acquisition is explicit; analysis reads the frozen file offline. Opening the dashboard does not refresh data. Re-downloading with unchanged dates still requests the fixed window.
- Adjusted prices account for splits/dividend adjustments; returns should not casually be treated as pure quoted-price appreciation.
- Simple returns, not log returns; 252 trading days/year; fixed annual risk-free rate 4%.
- Fully invested: weights sum to 1; weights bounded [0,1]; no leverage or short sales.
- Fresh historical data and forecasting are separate upgrades. Recomputing today on old data does not make the analysis current.

### Mathematics and source locations

`src/returns.py`:

```python
daily_returns = (prices / prices.shift(1) - 1).iloc[1:]
annual_expected_returns = daily_returns.mean() * 252
daily_covariance = daily_returns.cov()  # sample denominator T - 1
annual_covariance = daily_covariance * 252
```

For stock i:

- Daily return: `r[i,t] = P[i,t] / P[i,t-1] - 1`.
- Expected-return input: `μ[i] = 252 × mean(r[i])`.
- Covariance entry: `Σ_daily[i,j] = sum_t((r[i,t]-mean_i)(r[j,t]-mean_j)) / (T-1)`.
- Annual covariance: `Σ = 252 × Σ_daily`.
- Diagonal = individual variances; off-diagonal = pairwise covariance. Matrix is 10×10. Covariance is not correlation.
- Annualization ignores material cross-day return covariance; arithmetic mean annualization is not CAGR.

For portfolio weights w:

- Return: `μ_p = wᵀμ`.
- Variance: `σ_p² = wᵀΣw`.
- Volatility: `σ_p = sqrt(wᵀΣw)`.
- Sharpe: `(μ_p - r_f) / σ_p`.

`src/optimizer.py` uses SciPy SLSQP. The manuscript describes tolerance 1e-12, at most 1,000 iterations, objective scaling, and feasible warm starts. The inspected code confirmed the SLSQP architecture and scaling; do not treat every manuscript detail as independently tested.

`src/pipeline.py` exposes `run_mpt_analysis().to_dict()` containing metadata, annual_expected_returns, annual_covariance, GMV, maximum Sharpe, and efficient_frontier. Downstream consumers use structured results rather than reading plots or parsing CLI output.

### How a frontier point is obtained — no circularity

1. Prices produce individual means and covariance without any portfolio weights.
2. Solve GMV: minimize `wᵀΣw`, subject to sum(w)=1 and 0≤w≤1. No return target is needed.
3. Compute GMV's return `w_GMVᵀμ`; this is the first frontier target.
4. Final target = largest individual μ. With these constraints, that endpoint can be achieved by holding the highest-mean stock.
5. Generate 50 equally spaced targets: `target_k = μ_GMV + (k/49)(max(μ)-μ_GMV)`, k=0,...,49.
6. For each target, minimize variance subject additionally to `wᵀμ=target`. First point reuses GMV.
7. Check solver success, finite/bounded weights, weight sum and target achievement; recompute metrics.
8. Plot x=annual volatility, y=annual historical expected return. Each dot represents an entire weight vector.

The dataset supplies prices, not portfolios. MPT creates the portfolios. Investment amount only scales allocations afterward and does not change frontier weights.

### Profiles and allocation

- Low/Conservative fixed profile = GMV.
- Medium/Balanced fixed profile = sampled point closest in volatility to exact maximum Sharpe.
- High/Growth fixed profile = interior point near the volatility midpoint between maximum Sharpe and frontier endpoint; endpoint excluded, overlap possible.
- Preference buckets are a separate selection path using emphasis, maximum volatility and minimum historical return. They filter existing frontier points; no LLM-created weights or interpolation.
- Warnings include weight >40%, fewer than three holdings >1%, overlap and endpoints.
- Allocation uses Decimal monetary targets `amount × weight`, plus largest-remainder display rounding so totals reconcile.
- USD/INR are labels, not FX conversion. No share counts or trades.

### LLM role

- Groq-hosted `openai/gpt-oss-20b`, OpenAI-compatible Responses API; optional LangGraph, same-node sequential fallback.
- Seven-node workflow: load_analysis → build_profiles → select_buckets → fetch_news → allocate → explain → guardrail.
- Python produces a fact catalogue. LLM receives structured results/facts, not the frontier image.
- Four read-only tools: get_metadata, get_profile, get_asset_stats, get_frontier_point.
- Bounded to two requests and four tool calls per explanation.
- Latest manraj allows model-written answers with numeric tokens checked against cited facts; unsupported prose can be removed while facts remain.
- Python renders provenance, mandatory metrics/warnings and disclaimer. Explicit offline/fallback/unsupported states.
- Existing policy declines future prediction, live data, unknown tickers and personalized recommendations. Forecast integration would require explicit policy/schema/UI changes.
- Numerical grounding does not guarantee correct reasoning, relevance, comparisons, or forecast accuracy.
- Existing news module is an optional interface/sanitizer, not an implemented live sentiment or forecasting pipeline.

## Implemented versus missing on latest fetched manraj

Implemented in code inventory:

- Frozen-data baseline, sample covariance, historical return means, MPT/frontier.
- Fixed profiles and preference buckets; monetary targets/rounding.
- Grounded agent tools/provider/orchestration/fallback.
- Later concept explanations and grounded prose answers aware of user selections.
- FastAPI service and database-backed single-user saved plans/CSV.
- Next.js dashboard: Overview, Portfolio, Optimizer, Allocation, Saved Plans, AI Explainer, Settings.
- Analytics: sector breakdowns, correlation data, rebased prices, in-sample buy-and-hold hindsight simulation.
- Tests/CI exist; current passing status/count not established by running them here.
- Render API deployment/bootstrap support exists; hosted availability not verified.

Not implemented in this fetched source inventory:

- Separate ML/DL stock-return forecasting model.
- Advanced covariance estimators in production baseline.
- Research package for out-of-sample backtesting/bootstrap experiments reported in the PDF.
- Automatic live-data refresh, live news provider/sentiment model.
- Whole-share allocation, FX conversion, trade execution.
- Authentication/multi-user accounts, unrestricted financial RAG.

## Research-paper draft summary — manuscript claims, not repository verification

Title: **FinanceAI: An Integrated Portfolio Optimization and Grounded Generative AI Framework for Investor Decision Support**.

Source reviewed in earlier chat: `/Users/pranavbansal/Downloads/MajorProject.pdf`, 23 pages. Author/college fields are placeholders. This summary is supplied so no attachment is required.

Central contribution: separate deterministic numerical computation from LLM explanation, preserving reproducibility and numerical traceability. The paper explicitly does not claim improved investment performance or propose a new estimator.

### Full-sample results reported in Table 2

| Portfolio | Historical annual return | Annual volatility | Sharpe |
|---|---:|---:|---:|
| Equal weight | 24.69% | 19.64% | 1.053 |
| GMV / low | 13.94% | 12.48% | 0.796 |
| Maximum Sharpe | 34.04% | 19.81% | 1.517 |
| Medium, point 19 | 34.49% | 20.11% | 1.517 |
| High, point 37 | 53.97% | 36.30% | 1.376 |

- NVIDIA individual annual historical mean: 66.95%; this determines the upper frontier endpoint in the reported sample.
- Low largely JNJ/PG/XOM; high approximately 65.69% NVIDIA and 34.31% XOM, triggering warnings.
- Earlier chat examples using 14%/63%, artificial two-stock prices, or 35.28% targets were teaching examples, not actual dataset measurements.

### Walk-forward experiments reported in the manuscript

- January 2023–December 2025; 750 trading days; 36 roughly monthly rebalances.
- 504-day estimation window, 252-day robustness check; hold for next 21 trading days.
- Sample, Ledoit–Wolf, and EWMA covariance; historical mean returns throughout.
- Transaction-cost scenarios 0/10/25/50 bps and 300 stationary-bootstrap resamples for weight stability.
- Equal weight: return 35.96%, volatility 16.69%, Sharpe 1.915.
- Sample GMV: return 9.66%, volatility 11.52%, Sharpe 0.491.
- Sample maximum Sharpe: return 34.29%, volatility 21.21%, Sharpe 1.428.
- High profile Sharpe 1.701, with high return driven by NVIDIA concentration and substantial drawdown.
- No optimized strategy beat equal weight on risk-adjusted performance in this experiment. This does not establish universal inferiority of MPT.
- GMV reliably reduced risk; maximum-Sharpe weights were much less stable under resampling.
- Ledoit–Wolf slightly helped GMV. Tested EWMA decay 0.94 produced high turnover; this is evidence about that configuration, not all recency weighting.
- Some target-return SLSQP failures required retaining prior profile weights; fallback solver identified as future work.

**Repository discrepancy:** latest fetched README lists backtesting and advanced covariance as unimplemented; no research package was found. Do not claim these experiments can be reproduced from the branch without locating additional artifacts.

### Explanation experiments reported in the manuscript

- Fifteen questions compared no-data LLM, data-provided unchecked LLM, and grounded FinanceAI.
- Numeric attribution: 2.6%, 84.5%, and 100%, respectively, under the study's definition.
- Grounded: 14 live LLM completions and one labelled provider-error fallback.
- Correct figures did not prevent semantic mistakes: PG incorrectly named largest low-profile holding despite JNJ being larger.
- Offline stress tests rejected 557 faulty numeric cases and 1,800 structural/tampering cases; accepted 200 valid answers. Qualitative errors could pass.
- Reported 408 tests: 385 Python, 17 dashboard unit, 6 browser end-to-end. Not independently run in this chat.
- Claimed deterministic pipeline approximately 74 ms; LLM median approximately 3.4 seconds. Manuscript timings, not new measurements.

### Manuscript limitations/future work

Ten selected US large caps; short technology-rally-heavy evaluation; noisy historical means; no index benchmark; small explanation study with one model; no semantic guarantee. Suggested extensions include Indian equities, index benchmark, expected-return shrinkage/Black–Litterman, fallback solver, whole shares, semantic checks, investor studies.

## Relevant external research

Use these as background, not evidence that our implementation will succeed:

1. **Markowitz (1952), Portfolio Selection.** Foundational mean–variance allocation: optimize weights given means and covariance. It does not itself forecast stock returns. DOI: https://doi.org/10.1111/j.1540-6261.1952.tb01525.x
2. **DeMiguel, Garlappi & Uppal (2009), Optimal Versus Naive Diversification: How Inefficient is the 1/N Portfolio Strategy?** Across their tested models/datasets, estimated optimization did not consistently beat equal weighting out of sample; motivates an equal-weight benchmark and scrutiny of estimation error. Source consulted: https://doi.org/10.1093/rfs/hhm075
3. **Gu, Kelly & Xiu (2020), Empirical Asset Pricing via Machine Learning.** Compares linear and nonlinear methods for return prediction; finds benefits from nonlinear interactions in a much larger asset-pricing setting. Supports testing trees/neural networks, not assuming superiority on our tiny dataset. Source consulted: https://www.nber.org/papers/w25398

Other relevant papers cited in our manuscript, whose full texts were not independently reviewed during this chat:

- Merton (1980), *On Estimating the Expected Return on the Market*: difficulty estimating means.
- Best & Grauer (1991), *On the Sensitivity of Mean-Variance-Efficient Portfolios to Changes in Asset Means*: weight sensitivity to mean estimates.
- Chopra & Ziemba (1993), *The Effect of Errors in Means, Variances, and Covariances on Optimal Portfolio Choice*: relative effects of input estimation errors.
- Ledoit & Wolf (2004), *A Well-Conditioned Estimator for Large-Dimensional Covariance Matrices*: covariance shrinkage/stability.
- Black & Litterman (1992), *Global Portfolio Optimization*: combining equilibrium returns with views.
- Lopez-Lira & Tang, *Can ChatGPT Forecast Stock Price Movements? Return Predictability and Large Language Models*, arXiv:2304.07619: relevant starting point for headline-based return research; inspect the actual study and version before adopting methods. https://arxiv.org/abs/2304.07619
- FinQA and FinanceBench: numerical financial question-answering evaluation; relevant to explanation reliability, not proof of stock forecasting accuracy.

Verify primary sources before making detailed methodological or numerical claims about these papers. The old assistant sometimes discussed stable research concepts without fresh browsing; treat proposals below as hypotheses.

## Forecasting direction discussed — proposed, not implemented

Research question: **Can return forecasts improve portfolios relative to historical-average inputs?**

Improving μ does not directly improve Σ. They answer different questions. Rewriting pandas `.cov()` manually is not a meaningful research contribution; improving the estimator and testing its downstream effects can be.

Candidate plan, not finalized:

1. Predict each stock's next approximately 21-trading-day simple return.
2. Keep current stock universe initially; consider one pooled model across stocks. Shared market dates are correlated, so stock×day rows are not independent samples.
3. Compare historical mean and zero-return baselines with Ridge regression and gradient-boosted trees.
4. Features from information actually available at prediction time: past returns/momentum/reversal, moving-average distances, rolling volatility, recent drawdown. Market features require explicit additional data.
5. Hold covariance estimator fixed initially to isolate forecast effects. Then compare sample covariance with Ledoit–Wolf and tuned recency weighting separately.
6. Match the horizon of return, covariance, and risk-free inputs. Do not insert monthly forecasts into annual-input MPT unchanged or blindly annualize them.
7. Consider blending noisy forecasts with baseline estimates, fitted using validation data; not a predetermined improvement.
8. Add DL only if sufficient data and benchmark results justify it. No claim that LSTM/transformers are automatically more accurate.

### News extension

```text
Timestamped article available at date t
          ↓
Identify company, deduplicate, sanitize
          ↓
Event/sentiment features or text embedding
          +
Price/market features available at t
          ↓
Model trained against subsequent stock returns
          ↓
Forecast for a defined future period
```

An LLM may extract features but should not invent percentage effects. Positive news can accompany a falling price when expectations were higher or the information was already priced in. Correlation is not causal attribution.

News requires a historical point-in-time dataset not presently in the repository. Prevent leakage from revised articles, wrong publication timestamps, future context, and extractor-model knowledge of later events. Test price-only versus price-plus-news on identical evaluation periods.

### Evaluation requirements

- Chronological train/validation/test and walk-forward testing, never random mixing across dates.
- Training labels must have fully matured before the evaluation boundary. A 21-day label can cross the split even if its feature date is earlier.
- Fit scaling/feature selection/tuning only on training periods. Keep final test untouched; account for repeated model selection.
- Prediction metrics: errors against baselines, directional accuracy, cross-sectional ranking/information coefficient where suitable.
- Portfolio metrics: realized return, risk, drawdown, Sharpe, turnover and transaction costs.
- Compare A: historical mean/sample covariance; B: ML/sample covariance; C: historical mean/improved covariance; D: ML/improved covariance; plus equal weight and GMV.
- Report weak or negative results honestly. Better prediction error does not guarantee better portfolios.
- With unchanged Σ and constraints, GMV weights do not change when μ changes. Its displayed estimated return can change. Balanced/Growth weights and selection may change.

### Price projection clarifications

A horizon return forecast can imply a future value: `P_future = P_today × (1 + forecast_return)`. It is only as credible as the forecast. Current annual historical arithmetic means are not CAGR, and adjusted-price returns include dividend effects, so do not label a simple projection a precise future quoted share price.

Covariance alone cannot recover prices or unique future paths: it loses starting levels and temporal ordering. Means plus covariance still do not uniquely determine realized price paths. Simulation requires distributional assumptions and is not prediction validation.

## Where to resume

We have finished the high-level recap, branch inventory, basic MPT explanation, and initial forecasting brainstorming. No final model, horizon, dataset expansion, or implementation plan has been approved as fixed. No forecasting code exists from this work.

Help me turn this into a manageable, defensible major-project research plan. Start by distinguishing return estimation from covariance estimation in simple language, then settle the prediction target, available data, fair evaluation and integration boundary before coding. Preserve the working historical baseline and explicitly document any financial-assumption changes. If code access is available, re-read applicable repository instructions and refresh branch facts first.