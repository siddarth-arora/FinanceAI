# Experimental results: calibrated resampling support for explanation claims

All numbers below are read from `experiments/robust_claims/results/summary.json`,
written by `python -m experiments.robust_claims.analyse_results` from the run
outputs in `experiments/robust_claims/results/<run>/claims.parquet`. Paths in
brackets name the JSON field. Nothing was typed in by hand; the LaTeX tables are
generated from the same file by `make_tables.py`.

## 1. Runs

| Run | Data | Window | Dates | Claims | Period of claims | Schemes |
| --- | --- | --- | --- | --- | --- | --- |
| `ff10_main` | 10 FF industries, daily VW, 1970-01-02 to 2026-10-30 | 504 | 647 | 84,056 | 1971-12-29 to 2025-10-20 | SB21 (B=200; subsets 10/25/50/100), SB5, SB63, IID, GAUSS, SB21FIX, HALVES |
| `ff10_w252` | same | 252 | 659 | 85,615 | | SB21, HALVES |
| `ff30_robust` | 30 FF industries | 504 | 647 | 614,530 | | SB21 (B=100), HALVES |
| `system10` | 10 US large caps (AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, JNJ, XOM, PG), Yahoo Finance adjusted close, 2021-01-04 to 2025-12-31, rf 4% | 504 | 30 | 3,900 | 2023-01-05 to 2025-06-11 | SB21, IID, GAUSS, SB21FIX, HALVES |

Rebalance step 21 trading days; horizons H ∈ {63, 126, 252}; main horizon 126.
Calibration set: claims whose 252-day outcome window closes before 2000-01-01
(327 dates, 42,456 claims). Test set: claims dated 2000-01-01 or later (309
dates, 40,170 claims). Wall time for `ff10_main`: 633 s on all cores (about 7.7 s
per date per core); analysis 3 min 25 s.

## 2. How often in-sample-true claims hold (test, H = 126)

Pooled validity: **68.5%** [`ff10_main.h126.pooled.GROUNDED.valid_rate` = 0.6853].

| Group | n | Valid | Mean raw support |
| --- | --- | --- | --- |
| Allocation (portfolio) | 7,416 | 84.1% | |
| Risk, portfolios | 2,163 | 81.5% | |
| Risk, asset pairs | 13,905 | 82.1% | 0.950 |
| Return, portfolios | 2,781 | 52.5% | |
| Return, asset pairs | 13,905 | 47.8% | 0.762 |

Per template, see `ff10_main.h126.kinds` and Table 1 of the paper. Notable:

- `higher_sharpe(MS, EW)`: 309 claims, mean support **1.00**, validity **44.3%**
  (137 of 309), calibrated probability 0.526 [`ff10_main.headline.ms_beats_ew_sharpe`].
- `below_least_volatile(GMV)`: 309 claims, mean support 1.00 (minimum 0.97), validity 63.1%.
- `excludes`: 4,212 claims, validity 89.2%, AUROC 0.841; `holds`: AUROC 0.851.

## 3. Forecasting validity (test, H = 126; `ff10_main.h126.pooled`)

| Scorer | Brier | Log loss | ECE | AUROC | AURC |
| --- | --- | --- | --- | --- | --- |
| Truth only (GROUNDED) | 0.3147 | 2.898 | 0.315 | 0.500 | 0.334 |
| Group base rate | 0.1876 | 0.558 | 0.016 | 0.698 | 0.206 |
| SB21 raw | 0.2306 | 0.985 | 0.178 | 0.699 | 0.196 |
| **SB21 + isotonic (proposed)** | **0.1725** | **0.509** | **0.011** | **0.762** | **0.146** |
| SB5 + iso | 0.1732 | 0.512 | 0.012 | 0.759 | 0.149 |
| SB63 + iso | 0.1725 | 0.509 | 0.011 | 0.762 | 0.146 |
| IID + iso | 0.1743 | 0.517 | 0.012 | 0.754 | 0.152 |
| Gaussian + iso | 0.1748 | 0.518 | 0.011 | 0.752 | 0.154 |
| Fixed weights (SB21FIX) + iso | 0.1779 | 0.528 | 0.018 | 0.745 | 0.166 |
| Half-split + iso | 0.1790 | 0.531 | 0.013 | 0.741 | 0.166 |

Inference (`ff10_main.h126.inference`; circular moving-block bootstrap over
dates with block length equal to the Newey–West lag (7 at H = 126), because
outcome windows of nearby dates overlap; 2,000 replicates for Brier differences
and 500 for AUROC differences; Diebold–Mariano with the same Newey–West lag):

- Proposed − base rate: ΔBrier **−0.0151** [−0.0171, −0.0130], DM stat −14.37,
  p < 0.001; ΔAUROC **+0.063** [+0.055, +0.071].
- Proposed − half-split + iso: ΔBrier −0.0065 [−0.0079, −0.0049].
- Proposed − SB63 + iso: +0.00004, DM p = 0.86 (no difference).
- All other differences: DM p < 0.05.

Mean raw SB21 support was 0.858 against a validity of 0.685 (overconfident).

## 4. By group (`ff10_main.h126.groups`, `.selective`)

| Group | AUROC (SB21) | Brier base → proposed | τ_G | Coverage | Precision |
| --- | --- | --- | --- | --- | --- |
| Allocation | 0.858 | 0.1347 → 0.0986 | 0.541 | 92.5% | 87.9% |
| Risk, portfolios | 0.571 | 0.1507 → 0.1486 | none | 0% | – |
| Risk, asset pairs | 0.748 | 0.1470 → 0.1232 | 0.728 | 78.5% | 89.4% |
| Return, portfolios | 0.500 | 0.2494 → 0.2490 | none | 0% | – |
| Return, asset pairs | 0.486 | 0.2499 → 0.2498 | none | 0% | – |

## 5. Selective statement (target precision 90% on the calibration period)

| Scorer | Coverage | Precision | Valid share of withheld |
| --- | --- | --- | --- |
| SB21 + iso (proposed) | 44.2% | 88.8% | 52.4% |
| SB5 / SB63 / IID + iso | 44.1–44.3% | 88.9% | |
| Gaussian + iso | 16.9% | 88.4% | (no risk/asset threshold) |
| SB21FIX + iso | 31.2% | 89.6% | (no allocation threshold) |
| Half-split + iso | 12.7% | 93.6% | |
| Group base rate | 0% | – | no group reached 90% |

## 6. Robustness

| Setting | Truth only | Base rate | Proposed | AUROC | Cover. | Prec. | DM p vs base |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 ind., H = 63 | 0.3029 | 0.1821 | 0.1702 | 0.763 | 43.6% | 89.9% | < 0.001 |
| 10 ind., H = 126 | 0.3147 | 0.1876 | 0.1725 | 0.762 | 44.2% | 88.8% | < 0.001 |
| 10 ind., H = 252 | 0.3318 | 0.1959 | 0.1795 | 0.751 | 40.8% | 88.9% | < 0.001 |
| 10 ind., W = 252 | 0.3066 | 0.1903 | 0.1734 | 0.754 | 43.7% | 88.8% | < 0.001 |
| 30 ind., 293,478 test claims | 0.3161 | 0.1872 | 0.1763 | 0.743 | 39.9% | 91.4% | < 0.001 |

Test subperiods (`ff10_main.subperiods`, Brier): 2000–2009 0.3301 / 0.1957 /
0.1780; 2010–2019 0.3029 / 0.1828 / 0.1699; 2020–2025 0.3088 / 0.1823 / 0.1677
(truth only / base rate / proposed). The proposed scorer is lowest in every one.

Number of draws (`ff10_main.draws`, recalibrated): B = 10: Brier 0.1757, AUROC
0.750; 25: 0.1742; 50: 0.1735; 100: 0.1730; 200: 0.1725, AUROC 0.762.

## 7. Exploratory (post hoc, not confirmatory)

`ff10_main.exploratory_hybrid`: using fixed-weight support for realisation
claims and pipeline support for persistence claims gives pooled Brier 0.1712
(vs 0.1725), AUROC 0.764, coverage 48.3% at precision 89.0%; portfolio-risk
group AUROC 0.743 (vs 0.580 for SB21 + iso). This variant was defined after
seeing the group results and is reported only as a hypothesis for future work.

## 8. Case studies

**Ten-stock case** (`system10.h126`; tickers chosen with hindsight, so descriptive only; calibration maps from `ff10_main`, no
refit): 3,900 claims, validity 75.8%. Brier: truth only 0.2421, SB21 raw 0.1799,
SB21 + iso (ff10 maps) 0.1596, AUROC 0.761, ECE 0.060. Thirty dates over 2.5
years: evidence that the maps transfer, not of generalisation.

**Journal failure case** (`journal_failure_case`; no longer reported in the paper): the answer "PG, with a
weight of 29.1867%" about the GMV portfolio passes the numeric layer (L1) and
is rejected by the semantic layer (L2): the largest weight is JNJ (35.6552%).

## 9. Deviations from the plan

1. **Live language-model study not run.** `llm_study.py run` was executed once;
   all 20 requests to Groq returned HTTP 401 (`authentication_failed`) with the
   configured key. The attempt is archived in
   `results/llm_study/attempt_20261222_authentication_failed.json`. A second
   attempt on 2026-12-24 (model `openai/gpt-oss-120b`) failed the same way on
   all 20 requests (`attempt_20261224_authentication_failed.json`). No model
   results are reported; the paper evaluates structured claims only. Hypothesis H5 of the plan is untested.
2. **Sample start 1970** instead of the planned 1990, to give a pre-2000
   calibration period long enough for per-group isotonic maps.
3. **Precision target** 90% was set on the calibration period; test precision
   was 88.8% (a shortfall of 1.2 points).
4. **Hybrid scorer** (Section 7) was added after seeing the results and is
   labelled exploratory everywhere it appears.
5. **Paper shortened to 12 pages** after compilation: the method algorithm float
   was removed, 10 secondary references were dropped and the prose tightened.
   No result was removed; all numbers above remain in the tables or text.

## 10. Hypotheses (from `CONFERENCE_METHODOLOGY_PLAN.md`)

| Hypothesis | Outcome |
| --- | --- |
| H1: in-sample truth is a poor proxy for validity, which differs by family | Supported: 31.5% of true claims failed at H = 126; validity 84% (allocation), 82% (risk), about 50% (return) |
| H2: support discriminates valid from invalid claims within families (AUROC > 0.5) | Partly supported: allocation 0.858, risk/asset 0.748, risk/portfolio 0.571; **not** for return claims (0.486–0.500) |
| H3: raw support is overconfident; recalibrated support beats truth-only and base-rate scorers | Supported: raw ECE 0.178; recalibrated Brier 0.1725 vs 0.1876 (base rate) and 0.3147 (truth only), DM p < 0.001 |
| H4: selective statement raises precision at acceptable coverage | Supported: 88.8% at 44.2% coverage vs 68.5% stating all (90% target narrowly missed) |
| H5: LLM explanations contain heterogeneous claims that the verifier flags | Not tested (provider rejected the credentials) |

The main negative result: for return claims support has no discriminating
power (AUROC ≈ 0.5); resampling measures estimation noise in the sample and
cannot anticipate the non-persistence of mean returns.
