# Expected-return forecasting: findings

Research note for the stock-prediction workstream. It explains what was tried,
why, and what the results do and do not show. Every table and per-stock number
lives in [`results/RESULTS.md`](results/RESULTS.md), which
`python -m forecast.experiment` regenerates. This file is written by hand and
quotes only the headline numbers from that run.

Evidence labels used below:

- **Measured:** produced by the code in this repository on the frozen dataset
  (10 stocks, 2021-01-04 to 2025-12-31).
- **Interpretation:** our reading of the measurements.
- **Proposed:** not yet done.

## 1. The question

The optimizer needs two inputs per stock: an expected return (mu) and the
covariance between stocks (Sigma). Today mu is the **historical mean**: the
average daily return over the last 504 trading days, times 252. It describes the
past; it is not a forecast.

Question: **can a forecast of each stock's next-month return replace the
historical mean and give better portfolios?** Only mu changes in this work.
Sigma stays the 504-day sample covariance, which is workstream 1's topic.

## 2. How it was tested

- **Target:** each stock's simple return over the next 21 trading days, exactly
  the holding period of the paper's walk-forward test.
- **Inputs:** only prices up to the forecast date: past 1/3/6/12-month returns,
  distance from moving averages, recent volatility and drawdown.
- **No peeking:** at every monthly date the models are refitted using only rows
  whose 21-day outcome was already known by that date. Tests in
  `tests/forecast/` check this.
- **Test period:** 35 monthly forecasts per stock, January 2023 to November 2025,
  then the same 36-rebalance walk-forward portfolio test as the paper.
- **Conversion to the optimizer's annual mu:** 21-day forecast x 12, matching
  the repository's arithmetic convention (not compounded).

Assumptions and module layout are in [`README.md`](README.md).

**Check against the paper (measured).** Using the historical mean, the
experiment reproduces the paper's walk-forward Sharpe ratios exactly: equal
weight 1.915, GMV 0.491, Max Sharpe 1.428. The Medium and High profiles differ
slightly from `paper/results` (for example Medium 1.410 against 1.450). This
environment runs Python 3.11 with SciPy 1.17.1, while the requirements pin 1.18.1,
which needs a newer Python. Profiles pick one point from a sampled frontier, so
small solver differences can change the point chosen. Max Sharpe, GMV and equal
weight are unaffected, so conclusions below rest on them.

## 3. Round 1: standard models lost to the historical mean

| Method | Error vs historical mean (R2, > 0 is better) | Ranking skill (rank IC) |
|---|---:|---:|
| Historical mean (current) | 0 | 0.065 |
| Ridge regression | -0.141 | 0.084 |
| Gradient-boosted trees | -0.227 | 0.038 |
| Blend of Ridge and historical mean | -0.040 | 0.065 |
| 12-month momentum rule | -0.140 | 0.024 |

(Measured.) Every model had larger errors than the historical mean, and none
ranked stocks better than chance at the 5% level.

## 4. Diagnosis: overfitting, not underfitting

| Model | Score on training data (R2) | Score on new months vs historical mean (R2) |
|---|---:|---:|
| Ridge | 0.07 | -0.14 |
| Gradient-boosted trees | 0.48 | -0.23 |

(Measured.) Both models fit the data they were trained on and then did worse on
months they had not seen. That gap is the signature of overfitting. An underfit
model scores about the same on both, because it never learned anything to lose.
Two further signs point the same way: Ridge chose its strongest penalty in 24 of
36 months, and the blends mostly chose to rely on the historical mean. Every
time the model was allowed to learn less, it did better.

Why a dataset of about 10,000 rows still overfits (interpretation, supported by
the measurements):

1. **Far fewer independent examples than rows.** A 21-day outcome measured every
   day overlaps with the next day's by 20 days, so neighbouring rows are nearly
   copies. The number of genuinely independent outcomes is about the number of
   months, roughly 60 in the whole sample.
2. **The signal is tiny compared with the noise.** Every method misses by about
   9% per month on average. Whatever is predictable about next month's return is
   a small fraction of that.
3. **Much of the movement is market-wide.** 28% of the variation in outcomes is
   the whole market moving together that month, which stock-level price features
   cannot foresee.
4. **The past did not look like the future.** Training began in 2021-22, which
   included a falling market; the test ran through a rally. The models learned
   low average returns and forecast about 2% per month too low.

**Consequence:** a larger or deep-learning model would overfit more, not less.
The levers are fewer things to learn, more independent data, and targets with
less noise.

## 5. Round 2: methods chosen to fix overfitting

Three methods were fixed in advance from the diagnosis, run once, and are all
reported:

- **Bayes-Stein shrinkage** (Jorion, 1986). It keeps the historical mean but pulls
  each stock part of the way towards a common average. The amount (40 to 78%,
  57% on average here) comes from a formula based on how noisy the means are,
  so nothing is fitted to outcomes. This is classical statistics, not machine
  learning.
- **Cross-sectional Ridge.** It predicts only how each stock will do **relative to
  the other nine** that month, from features ranked across stocks. This removes
  the market-wide noise (point 3) and the training-period bias (point 4). The
  historical mean is one of its inputs, and the overall level is set to the
  stocks' average historical mean.
- **Combination:** the simple average of the two.

| Method | Error vs historical mean (R2) | Ranking skill (rank IC, p-value) | Max Sharpe portfolio Sharpe |
|---|---:|---:|---:|
| Historical mean (current) | 0 | 0.065 (0.13) | **1.428** |
| Bayes-Stein | **+0.017** | 0.065 (0.13) | 1.340 |
| Cross-sectional Ridge | +0.006 | **0.131 (0.009)** | 0.904 |
| Combination | +0.016 | 0.104 (0.03) | 1.176 |

(Measured.) All three beat the historical mean as **forecasts**: lower error, and
the cross-sectional Ridge ranks stocks better than chance (p = 0.009), the
first result in this project to pass that test. None beat it as **optimizer
input** for Max Sharpe. The High profile with Bayes-Stein was slightly ahead
(1.727 against 1.680), but no difference is statistically significant, and no
optimized strategy beat equal weight (1.915).

## 6. Why better forecasts gave worse portfolios

(Measured.) In an average month the historical mean puts the stocks' annual mu
about 25 percentage points apart (standard deviation across stocks); the round-2
methods put them about 10 apart.

(Interpretation.) Narrowing those gaps is exactly what reduces forecast error:
the historical mean is overconfident, for example expecting very high returns
from NVDA. But Max Sharpe weights are driven by the gaps between mu values. When
the gaps shrink, the optimizer leans on the covariance and moves towards the
minimum-variance portfolio (GMV), which returned little during this rally (Sharpe
0.491). The historical mean's overconfidence was wrong as a forecast yet
happened to pay off here, because the stocks it favoured kept leading.

Lesson: **forecast accuracy and portfolio quality are different targets.** A
forecast that ranks stocks well can still be poor optimizer input if the
differences between its values are too small or too large.

## 7. What can and cannot be claimed

Can be claimed (measured, on this sample):

- Off-the-shelf ML forecasts of monthly returns overfit on this dataset and lose
  to the historical mean.
- Shrinkage-based and cross-sectional forecasts beat the historical mean on
  forecast error, and the cross-sectional model's ranking skill is statistically
  significant.
- None of the forecasts improved the Max Sharpe portfolio, and nothing beat
  equal weight.

Cannot be claimed:

- That any method will forecast future returns well. 35 test months of 10 large
  US stocks in a technology-led rally is a narrow sample.
- That round 2 has a clean test result. It was designed after round 1 had been
  evaluated on the same 35 months, so those months are no longer untouched.
  Trying more variants until a portfolio number beats 1.428 would be selecting on
  noise, so it was not done.
- Any change to the application. The API, agent and dashboard still use the
  historical mean, which is still described as historical, not predicted.

## 8. Next steps (proposed)

1. **Combine the ranking with a realistic scale.** Keep the cross-sectional
   Ridge's ordering of stocks but set how far apart mu values are from the
   historical mean's spread (or a shrunk version). This addresses section 6
   directly. It must be judged on data none of this work has seen.
2. **More independent data for training only.** A longer history (for example
   from 2010) and/or more stocks for training the forecaster, while the portfolio
   stays the same 10 stocks. This is the strongest lever against overfitting. It
   needs the team's approval and an explicit, separate download command.
3. **A clean holdout.** Freeze the method now, then evaluate once on 2026 data
   when it exists.
4. **Coordinate with workstream 1.** Repeat the comparison with their improved
   covariance (historical or forecast mu, with sample or improved Sigma).

## 9. Reproduce

```bash
pip install -r requirements.txt -r agent/requirements.txt -r forecast/requirements.txt
python -m forecast.experiment     # offline, about 2 minutes; rewrites forecast/results/
python -m pytest tests/forecast -q
```

Outputs: `results/RESULTS.md` (all tables), `results/predictions.csv` (every
forecast and outcome), `results/tuning.csv` (per-month tuning choices),
`results/results.json` (raw metrics).
