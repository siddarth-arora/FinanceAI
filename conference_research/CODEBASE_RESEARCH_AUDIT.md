# Codebase and Research Audit

Branch: `research/conference-methodology-v2`, created from `feature/portfolio-review`
at commit `b6ea522` (the most complete line of work; `main` lags it by the
covariance study, the expected-return study and the portfolio review). The
working tree was clean when the branch was created; no other branch was modified.

## 1. Repository architecture (verified by reading the code)

| Layer | Path | What it does (verified) |
| --- | --- | --- |
| Baseline data | `src/download_data.py`, `src/data_loader.py`, `data/raw/stock_prices.parquet` | Explicit Yahoo Finance download (only network step), validated frozen Parquet of 10 US stocks, 2021-01-04 to 2025-12-31 (1,255 prices, 1,254 returns) |
| Baseline estimators | `src/returns.py` | Simple daily returns; arithmetic mean x252; N-1 sample covariance x252; opt-in Ledoit-Wolf constant-correlation shrinkage |
| Portfolio math | `src/portfolio.py` | w'mu, w'Sigma w, volatility, Sharpe; long-only, fully invested validation (tolerance 1e-8) |
| Optimiser | `src/optimizer.py` | SLSQP (ftol 1e-12, 1,000 iterations): GMV, maximum Sharpe, target-return minimum variance, 50-point upper frontier from GMV; every solve re-validated, failure raises |
| Pipeline | `src/pipeline.py` | `run_mpt_analysis()` -> structured, JSON-serialisable payload |
| Decision layer | `agent/profiles.py`, `agent/preferences.py`, `agent/allocation.py`, `agent/formatting.py` | Low/medium/high profiles chosen by fixed rules from frontier points; concentration (>=40%) and few-material-holdings (<3 above 1%) warnings; exact decimal allocation with largest-remainder display |
| Grounded explainer | `agent/explainer.py`, `agent/guardrails.py`, `agent/provider.py`, `agent/graph.py` | Python-written fact catalogue; Groq `gpt-oss-20b` selects fact IDs and may add prose; `validate_answer` admits prose only if its numeric tokens are a subset of the cited facts' tokens; deterministic fallback; LangGraph orchestration |
| Portfolio review | `review/` | Multi-stage review (selection, risk, optional news, synthesis via ChatGroq strict JSON, validator that re-runs selection) |
| Service and UI | `api/`, `gui/`, `analytics/` | FastAPI service, Next.js dashboard, display analytics (in-sample buy-and-hold simulation labelled as hindsight) |
| Research code | `paper/experiments/`, `forecast/` | Journal experiments: walk-forward vs 1/N, covariance-estimator study, bootstrap weight stability, LLM U0/U1/G comparison; expected-return forecasting study |
| Tests | `tests/` | 332 test functions before this branch (offline, synthetic fixtures; sockets blocked in agent tests) |

Dependencies (baseline): numpy, pandas, scipy, matplotlib, pyarrow. Agent extras:
openai SDK, langgraph, langchain-groq. No LaTeX distribution is installed on the
development machine.

## 2. The journal manuscript (the work that must not be re-presented)

Source read in full: the submitted PDF *Language Model Explanations of Portfolio
Optimisation with Deterministic Numerical Verification: A Decision-Support
Framework* (Arora, Bansal, Rani, Cheema, Rana; PEC Chandigarh), with the earlier
LaTeX draft in `paper/main.tex` titled *FinanceAI: An Integrated Portfolio
Optimization and Grounded Generative AI Framework for Investor Decision Support*.

| Item | Journal paper |
| --- | --- |
| Problem | LLM explanations of optimised portfolios misstate or invent figures |
| Objective | Keep all arithmetic deterministic; let the model select verified facts; make every displayed figure traceable |
| Method | Long-only Markowitz (GMV, max Sharpe, 50-point frontier); rule-based profiles; exact allocations; fact catalogue; LLM selects fact IDs; numeric-token subset check (Eq. 12); multi-stage review with re-selection validator |
| Data | 10 US large caps, Yahoo Finance, 2021-2025 |
| Experiments | In-sample portfolios; walk-forward 2023-2025 vs 1/N with costs; LW and EWMA covariances; forecast-based expected returns; stationary bootstrap of weight stability (B = 300); 15-question LLM comparison U0/U1/G; numerical-consistency checks |
| Findings | No optimised portfolio beat 1/N out of sample; GMV gave lowest volatility; max-Sharpe weights unstable (mean L1 0.73); grounded prose 100% figure-attributable vs 84.5% for U1; one grounded answer named the wrong largest holding with a correct figure |
| Stated limitations | Numerical not semantic guarantee; 10 hindsight-chosen stocks; short test period; one model, one annotator, 15 questions; no index benchmark; solver failures |

**Contributions that must not be claimed again:** the deterministic engine, the
profile rules, the decimal allocation, the fact-ID architecture, the numeric
subset check, the review workflow, the 1/N walk-forward comparison, the
covariance and expected-return studies, the bootstrap of weight stability as a
portfolio diagnostic, and the U0/U1/G attribution comparison. The conference
paper may reuse the engine as infrastructure and must cite (disclose) the
journal submission when it does.

## 3. Research opportunities found in the audit

1. **Semantic errors pass numeric grounding.** The journal's own failure case
   ("PG, with a weight of 29.1867%"; JNJ is larger) shows the check verifies
   tokens, not relations. Fixing this alone is an incremental extension.
2. **True-in-sample is not the right notion of truth for statistical claims.**
   The journal measured that max-Sharpe weights move a lot under resampling, but
   the explainer still states every in-sample-true comparison or superlative as
   plain fact. Nobody in the repository (or, per the literature search, in the
   literature) measures whether *explanation claims* survive estimation error or
   the passage of time, nor whether a robustness score predicts that.
3. The data limitation (10 hindsight-chosen stocks, 2021-2025) prevents any
   multi-regime evaluation; survivorship-free industry portfolios with decades of
   history are available from the Kenneth French data library.

## 4. Reusable components for the new study

* `src.optimizer.optimize_global_minimum_variance` and
  `optimize_maximum_sharpe_ratio` (called unchanged in every resample).
* `src.returns` estimators (re-implemented in numpy for speed inside the
  bootstrap and asserted equal in a test).
* `agent.profiles` thresholds (1% material weight, 40% concentration) so claim
  semantics match the system's warnings.
* `agent.guardrails._numbers` (the numeric layer) and
  `agent.provider.GroqExplainer` (credential handling and the bounded request).

## 5. Limitations of this audit

The journal's supplementary material (fault injection, review evaluation) is not
in the repository and was not assessed. Overlap was judged against the submitted
PDF and the repository; no other submission by the authors was inspected.
