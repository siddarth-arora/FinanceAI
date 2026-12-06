# Covariance-estimation study: does a better Σ estimate improve risk calibration?

Scripts: `paper/experiments/covariance_study.py` (helpers in `common.py`). Data: frozen
`data/raw/stock_prices.parquet`, 10 US stocks, daily simple returns 2021-01-05 to
2025-12-31. Full numbers: `covariance_study.json`. Frozen validation choices:
`covariance_study_validation.json`. Figures: `paper/figures/cov_study_*`. The baseline
(`src/`) is unchanged; μ is the baseline historical mean of each window throughout.

## Design

- Walk-forward, long-only, fully invested, rf = 4%, ×252. Rebalance every 21 trading days
  on the existing grid (504 + 21k, extended back to index 252), hold 21 days.
- **Validation** rebalances: 2023 (12) for the 504-day window; 2022–2023 (24) for the
  252-day robustness window. **Test**: 24 rebalances, 2024-01-08 to 2025-12-10
  (498 trading days). The last validation hold ends 2024-01-05, before the first test hold.
- Every choice was frozen by `--phase validate` before `--phase test` computed any
  test-date number. The test phase ran once with those choices. A later identical re-run
  checked that the output is the same. Nothing was re-tuned after the test.
- Primary metric: QLIKE (Patton 2011) of predicted daily portfolio variance h = wᵀΣw against
  the realised variance of the fixed-weight portfolio over the next 21 days. It is computed
  for GMV, equal weight (1/N) and the medium profile (built from each Σ with the baseline
  frontier and profile selector).
- Significance:
  - QLIKE: Diebold-Mariano test with Newey-West variance, the Harvey-Leybourne-Newbold
    correction and Student-t(23).
  - Realised volatility: Ledoit & Wolf (2011) studentised test of the log-variance ratio
    against the sample-Σ portfolio. It uses a paired stationary bootstrap (mean block 21,
    5,000 draws, seed 7) with a Newey-West standard error, lag 5.
  - Confidence intervals: 95% percentile intervals from the same bootstrap.
- Every Σ is asserted to be finite, symmetric and PSD (never repaired). No assertion failed.

## What validation chose (both windows)

| Choice | 504-day | 252-day | Validation evidence (mean GMV QLIKE) |
|---|---|---|---|
| EWMA λ | **0.97** | **0.97** | 504d: 0.94→0.100, 0.96→0.062, **0.97→0.054**, 0.98→0.061, 0.99→0.099 |
| Blend look-back K | **12** | **12** | 504d: K=6 0.085, K=12 0.056. 252d: 0.137 vs 0.136 (effectively a tie) |
| Best constant α | **1.0** | **1.0** | QLIKE falls monotonically in α. The constant blend is therefore *identical* to EWMA(0.97) |

For reference, validation QLIKE (504 d): sample 0.133, LW-identity 0.145, LW-cc 0.136.
LW shrinkage is small: identity-target intensity has mean 0.032 (range 0.020–0.051), and
constant-correlation intensity has mean 0.061 (range 0.040–0.101). With the 252-day window
they are 0.062 and 0.107. The α = 0 and α = 1 ablations reproduce LW-cc and EWMA(0.97)
exactly (asserted in code), so they are not repeated in the tables.

## Test results, 504-day window (primary)

GMV portfolio. "Pred/real vol" is predicted ÷ realised volatility, so above 1 means the
model over-states risk. The DM and LW p-values compare each estimator with the sample-Σ
portfolio and are not adjusted for multiple comparisons.

| Estimator | Mean QLIKE | Median QLIKE | Pred/real vol (mean, median) | DM p (QLIKE vs sample) | Realised vol [95% CI] | Vol ratio vs sample [95% CI] | LW var-test p | Avg turnover | Eff. N | Sharpe gross / 50 bps | Max DD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Sample (baseline) | 0.456 | 0.156 | 1.22, 1.30 | — | 11.35% [8.94%, 14.56%] | 1 (ref.) | — | 7.32% | 4.15 | 0.88 / 0.84 | -11.95% |
| LW, identity target | 0.468 | 0.172 | 1.25, 1.34 | 0.002 | 11.32% [8.84%, 14.62%] | 0.997 [0.975, 1.019] | 0.674 | 6.92% | 4.37 | 0.94 / 0.90 | -12.06% |
| LW, constant-correlation | 0.452 | 0.151 | 1.23, 1.30 | 0.569 | 11.38% [8.98%, 14.59%] | 1.003 [1.000, 1.005] | 0.042 | 7.12% | 4.16 | 0.87 / 0.83 | -11.97% |
| EWMA λ=0.94 | 0.663 | 0.245 | 0.88, 0.76 | 0.256 | 11.44% [9.15%, 14.55%] | 1.008 [0.957, 1.061] | 0.757 | 55.56% | 4.50 | 0.72 / 0.42 | -11.64% |
| EWMA λ=0.97 (chosen) | 0.403 | 0.092 | 1.00, 0.95 | 0.548 | 11.16% [8.90%, 14.21%] | 0.983 [0.944, 1.023] | 0.386 | 34.06% | 4.68 | 0.81 / 0.63 | -11.44% |
| Adaptive blend (K=12) | 0.345 | 0.064 | 1.07, 1.04 | 0.201 | 10.99% [8.76%, 14.02%] | 0.968 [0.938, 0.999] | 0.047 | 26.87% | 4.66 | 0.90 / 0.75 | -11.02% |
| Average of 1–4 | 0.382 | 0.126 | 1.23, 1.26 | 0.227 | 11.10% [8.80%, 14.20%] | 0.978 [0.964, 0.991] | 0.005 | 11.70% | 4.29 | 0.88 / 0.82 | -11.57% |

Risk calibration beyond GMV (GMV alone flatters matrices that under-state risk):

| Estimator | EW mean QLIKE | EW pred/real vol (mean) | EW DM p | Medium mean QLIKE | Medium pred/real vol (mean) | Medium DM p | Medium realised vol | Medium LW p |
|---|---|---|---|---|---|---|---|---|
| Sample (baseline) | 0.636 | 1.50 | — | 0.380 | 1.24 | — | 22.82% | — |
| LW, identity target | 0.636 | 1.48 | 0.971 | 0.377 | 1.24 | 0.514 | 22.32% | 0.408 |
| LW, constant-correlation | 0.636 | 1.49 | 0.835 | 0.380 | 1.24 | 0.916 | 22.98% | 0.776 |
| EWMA λ=0.94 | 0.579 | 1.18 | 0.701 | 0.674 | 0.96 | 0.071 | 20.73% | 0.595 |
| EWMA λ=0.97 (chosen) | 0.519 | 1.26 | 0.229 | 0.450 | 1.08 | 0.297 | 18.59% | 0.086 |
| Adaptive blend (K=12) | 0.506 | 1.29 | 0.064 | 0.381 | 1.16 | 0.975 | 18.85% | 0.121 |
| Average of 1–4 | 0.564 | 1.45 | 0.024 | 0.354 | 1.26 | 0.363 | 21.21% | 0.254 |

GMV by calendar year:

| Estimator | 2024 vol | 2024 QLIKE | 2024 LW p | 2025 vol | 2025 QLIKE | 2025 LW p |
|---|---|---|---|---|---|---|
| Sample (baseline) | 9.61% | 0.212 | — | 12.87% | 0.700 | — |
| LW, identity target | 9.45% | 0.228 | 0.009 | 12.92% | 0.709 | 0.563 |
| LW, constant-correlation | 9.65% | 0.213 | 0.009 | 12.89% | 0.692 | 0.233 |
| EWMA λ=0.94 | 9.49% | 0.492 | 0.808 | 13.11% | 0.834 | 0.543 |
| EWMA λ=0.97 (chosen) | 9.11% | 0.230 | 0.204 | 12.90% | 0.576 | 0.929 |
| Adaptive blend (K=12) | 9.05% | 0.167 | 0.134 | 12.64% | 0.523 | 0.394 |
| Average of 1–4 | 9.28% | 0.208 | 0.016 | 12.67% | 0.556 | 0.243 |

Equal-weight realised volatility over the test was 16.70%.

## Test results, 252-day window (robustness)

EWMA rows are almost identical to the 504-day run because weights older than 252 days are
below 0.0005 at λ ≤ 0.97.

| Estimator | Mean QLIKE | Median QLIKE | Pred/real vol (mean, median) | DM p (QLIKE vs sample) | Realised vol [95% CI] | Vol ratio vs sample [95% CI] | LW var-test p | Avg turnover | Eff. N | Sharpe gross / 50 bps | Max DD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Sample (baseline) | 0.492 | 0.111 | 1.16, 1.09 | — | 11.03% [8.58%, 14.36%] | 1 (ref.) | — | 11.62% | 4.89 | 1.21 / 1.14 | -11.88% |
| LW, identity target | 0.496 | 0.131 | 1.19, 1.13 | 0.638 | 11.06% [8.54%, 14.50%] | 1.003 [0.986, 1.020] | 0.693 | 10.14% | 5.28 | 1.25 / 1.19 | -11.97% |
| LW, constant-correlation | 0.480 | 0.139 | 1.17, 1.09 | 0.441 | 11.06% [8.61%, 14.39%] | 1.003 [0.998, 1.007] | 0.252 | 10.98% | 4.92 | 1.14 / 1.08 | -11.93% |
| EWMA λ=0.94 | 0.663 | 0.245 | 0.88, 0.76 | 0.389 | 11.44% [9.15%, 14.55%] | 1.037 [0.967, 1.113] | 0.262 | 55.56% | 4.50 | 0.72 / 0.42 | -11.64% |
| EWMA λ=0.97 (chosen) | 0.404 | 0.093 | 1.00, 0.95 | 0.465 | 11.16% [8.90%, 14.21%] | 1.012 [0.959, 1.068] | 0.596 | 34.08% | 4.68 | 0.81 / 0.63 | -11.44% |
| Adaptive blend (K=12) | 0.474 | 0.054 | 1.03, 1.00 | 0.738 | 11.22% [8.85%, 14.43%] | 1.017 [0.991, 1.044] | 0.196 | 25.85% | 4.89 | 0.92 / 0.78 | -11.93% |
| Average of 1–4 | 0.418 | 0.078 | 1.16, 1.09 | 0.253 | 10.96% [8.59%, 14.17%] | 0.993 [0.977, 1.010] | 0.368 | 15.03% | 4.96 | 1.09 / 1.01 | -11.45% |

| Estimator | EW mean QLIKE | EW pred/real vol (mean) | EW DM p | Medium mean QLIKE | Medium pred/real vol (mean) | Medium DM p | Medium realised vol | Medium LW p |
|---|---|---|---|---|---|---|---|---|
| Sample (baseline) | 0.593 | 1.34 | — | 0.571 | 1.08 | — | 19.61% | — |
| LW, identity target | 0.592 | 1.30 | 0.922 | 0.576 | 1.09 | 0.394 | 20.09% | 0.008 |
| LW, constant-correlation | 0.593 | 1.33 | 0.990 | 0.569 | 1.10 | 0.802 | 20.18% | 0.000 |
| EWMA λ=0.94 | 0.579 | 1.18 | 0.931 | 0.807 | 0.94 | 0.434 | 19.85% | 0.795 |
| EWMA λ=0.97 (chosen) | 0.519 | 1.26 | 0.498 | 0.619 | 1.05 | 0.808 | 19.01% | 0.328 |
| Adaptive blend (K=12) | 0.594 | 1.23 | 0.986 | 0.747 | 1.03 | 0.099 | 19.19% | 0.360 |
| Average of 1–4 | 0.550 | 1.32 | 0.185 | 0.527 | 1.11 | 0.464 | 19.54% | 0.733 |

| Estimator | 2024 vol | 2024 QLIKE | 2024 LW p | 2025 vol | 2025 QLIKE | 2025 LW p |
|---|---|---|---|---|---|---|
| Sample (baseline) | 8.65% | 0.125 | — | 12.98% | 0.859 | — |
| LW, identity target | 8.67% | 0.127 | 0.653 | 13.03% | 0.865 | 0.718 |
| LW, constant-correlation | 8.69% | 0.122 | 0.252 | 13.01% | 0.838 | 0.492 |
| EWMA λ=0.94 | 9.49% | 0.492 | 0.017 | 13.11% | 0.834 | 0.729 |
| EWMA λ=0.97 (chosen) | 9.11% | 0.231 | 0.001 | 12.90% | 0.576 | 0.766 |
| Adaptive blend (K=12) | 8.98% | 0.208 | 0.049 | 13.08% | 0.740 | 0.525 |
| Average of 1–4 | 8.69% | 0.136 | 0.301 | 12.83% | 0.701 | 0.134 |

## Significance, honestly read

- **QLIKE (primary metric).** No estimator calibrates GMV or medium-profile risk
  significantly better than the sample covariance in either window. Every estimator with a
  lower mean QLIKE than sample has DM p ≥ 0.20.
  - For GMV, the one significant QLIKE result goes the other way: LW-identity is *worse*
    than sample (p = 0.002, Holm 0.010, 504-day only).
  - For equal weight, the average of 1–4 is better at p = 0.024 unadjusted (504-day). It
    does not survive Holm over six comparisons (0.14), and it is not significant at
    252 days (p = 0.19).
- **Realised GMV volatility.**
  - Primary window, before adjustment: three estimators differ from sample at p < 0.05.
    The adaptive blend is 3.2% lower in relative terms (10.99% vs 11.35%, p = 0.047). The
    average of 1–4 is 2.2% lower (p = 0.005). LW-cc is 0.3% *higher* (p = 0.042).
  - After a Holm correction over the six comparisons, only the average of 1–4 remains
    (p = 0.032).
  - None of these hold in the 252-day robustness run (all p ≥ 0.20). There the blend is
    1.7% *higher* than sample. Per-year tests give mixed signs; for example, in 2024 at
    252 days, EWMA(0.97) is significantly *more* volatile than sample (p = 0.001).
- The absolute differences are a few tenths of a percentage point of annual volatility.
  That is far inside the bootstrap CIs of each level, which span about 9–14.5%.

## Other observations

- **Direction of the bias.** In this test period the slow estimators (sample, LW,
  average) *over*-state GMV risk by about 20–30% (mean pred/real ≈ 1.2) and equal-weight
  risk by 30–50% (1.30–1.50). 2024 was calmer than the 2022–23 training windows. EWMA(0.97) is the
  only estimator whose mean ratio is about 1.00, but it under-predicts on 58% of dates and
  over-reacts after the April-2025 spike (figure a). The adaptive blend sits between, at 1.07.
- **Turnover is the real cost of responsiveness.** Average one-way GMV turnover per
  rebalance:

  | Estimator | Turnover |
  |---|---|
  | Sample | 7% |
  | LW variants | 7% |
  | Average of 1–4 | 12% |
  | Adaptive blend | 27% |
  | EWMA(0.97) | 34% |
  | EWMA(0.94) | 56% |

  At 50 bps the blend gives up about 1.6 pp/yr of net return against sample's 0.45 pp
  (504-day). EWMA(0.94), the existing paper's EWMA setting, is the worst GMV estimator on QLIKE,
  realised volatility and turnover alike.
- **α path (figure b).** In the 504-day run α_t starts at 1 and drifts to about 0.4–0.5
  through 2025. In the 252-day run it jumps between 0 and 1. The data do not pin down a
  stable blend weight.
- **Medium profile.** The baseline refused a frontier point on 0–6 dates per estimator
  (out of 36 in the 504-day run and 48 in the 252-day run). Weights were carried forward
  as in the existing study (counts in the JSON). At 252 days, both LW variants make the
  medium portfolio significantly *more* volatile than sample (LW-cc 20.18% vs 19.61%,
  p < 0.001; LW-identity p = 0.008).
- Sharpe ratios are reported in the JSON with CIs, which are all very wide (roughly −0.15
  to 2.6).
  They were not used to rank estimators.

## Limitations

- **Small sample.** 24 test rebalances, 10 assets, one market regime. With 24 monthly QLIKE
  observations the DM test has little power, so a non-significant result here is weak
  evidence of no effect, not proof of equivalence.
- **Noisy validation.** Choosing λ and K on 12 validation dates is noisy. The 252-day K
  choice was a near tie.
- **Warm-up.** The blend's 504-day run scored its 2022 warm-up history with truncated
  windows (252–483 days, because data start in 2021). This affects validation only.
- **Short last hold.** The last test hold is 15 days, not 21.
- **Fixed weights in the calibration metric.** Realised variance uses fixed target weights
  over the hold; the performance simulation lets weights drift, as in the existing study.
- **Single cost model.** Costs are linear in one-way turnover; there is no market-impact
  model.

## Verification (added after the study; no study number changed)

Script: `paper/experiments/covariance_verification.py` (seed 11, about 2 minutes).
Output: `covariance_verification.json`. It checks the study's machinery, not its
conclusions.

- **Reproducibility.** A full re-run of `--phase validate`, `--phase test` and
  `--phase figures` from the committed code changed no number. Only run metadata
  differed: git commit, elapsed time, a file hash that embeds them, and PDF timestamps.
- **Formulas.** Each estimator was compared with an independent, deliberately
  unvectorised implementation from the papers. Maximum absolute differences:
  LW constant-correlation 1e-19 with identical intensity; LW identity 3e-20; EWMA 4e-20.
  Sample covariance matches pandas `.cov()` to 7e-17 relative (float rounding, not bit
  for bit). The DM statistic with no HAC lag reproduces SciPy's one-sample t-test
  p-value exactly. QLIKE is zero only at h = r, and its expected value is minimised at
  the true variance.
- **No lookahead.** Replacing every return from date t onward with noise moves the
  estimates at t by 1e-15 relative. Copying the unchanged array to new memory moves
  them by exactly the same amount, so this is summation order, not leakage. Blend
  weights ignore any scored hold that has not finished by t. The last validation hold
  ends 2024-01-05; the first test rebalance is 2024-01-08.
- **Test size under a true null (nominal 5%).**

  | Test | Simulation shaped like the study | False-rejection rate |
  |---|---|---|
  | Diebold-Mariano (HLN, t(23)) | 24 skewed QLIKE losses, independent forecast errors | 6.4% (±0.15%) |
  | Diebold-Mariano | same, forecast-error persistence 0.5 | 7.2% |
  | LW (2011) variance test | 498 days, t(5), volatility clustering, correlation 0.98 | 6.6% (±1.1%) |
  | LW (2011) variance test | same, correlation 0.8 | 7.2% (±1.2%) |

  Both tests reject a little too often, by about 1.3 to 1.4 times the nominal rate.
  This is plausible for a Bartlett HAC estimate at these sample sizes; Ledoit and Wolf
  recommend a prewhitened kernel, which this implementation does not use. The p-values
  near 0.05 (blend 0.047, LW-cc 0.042) should therefore be read as weaker than stated.
  The Holm-adjusted 0.032 for the average of 1–4 is borderline rather than firm.
- **Power.** For a true volatility ratio of 0.978 (the average of 1–4), the variance
  test rejects in 31% of samples; at 0.968 (the blend) in 49%. The study could easily
  miss effects of this size, which supports reading "not significant" as weak evidence
  rather than proof of equivalence.

**Effect on the conclusion.** None of these checks changes the conclusion. If
anything, the over-sized tests make the few significant results weaker, which
strengthens the decision to keep sample covariance as the default.

## Conclusion

On this dataset and test period, **no alternative covariance estimator gives a
statistically reliable improvement over the sample covariance** in risk calibration, which
was the primary metric. Neither does any give a reliable improvement in realised GMV
volatility that survives both a multiple-comparison correction and the robustness window.

The only Holm-surviving effect is a 2.2% relative volatility reduction for the equal
average of Σ estimators in the 504-day run, and it disappears at 252 days.

The faster estimators (EWMA 0.97, adaptive blend) do track volatility levels better, with
lower median QLIKE and predicted/realised ratios near 1. They pay for it with 4–5× the
turnover, and their QLIKE gains are not significant.

Ledoit-Wolf shrinkage (either target) is close to a no-op at N = 10 with 252–504
observations: intensity is 3–11%, and portfolios and calibration are almost identical to
sample. The evidence does not support replacing the baseline's sample covariance. At most it
supports an *opt-in* estimator, clearly labelled, for users who want a more responsive risk
figure and accept higher turnover.
