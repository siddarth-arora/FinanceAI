# forecast/ — research-only expected-return forecasts

Tests whether a 21-day return forecast improves portfolios compared with the
baseline's historical-mean expected returns. It is an experiment, not a
supported feature: `src/`, the API, the agent and the dashboard still use
historical arithmetic means, and nothing here labels mu as a prediction to users.

Findings and their interpretation: [`FINDINGS.md`](FINDINGS.md). All tables:
[`results/RESULTS.md`](results/RESULTS.md).

```bash
pip install -r forecast/requirements.txt   # scikit-learn, on top of the baseline/agent requirements
python -m forecast.experiment              # offline, ~2 minutes; writes forecast/results/
python -m pytest tests/forecast -q
```

| Module | Responsibility |
| --- | --- |
| `dataset.py` | Point-in-time features, 21-day forward label, purged training rows, x12 annualisation |
| `baselines.py` | Historical mean (current method), zero, constant, 12-month momentum, 1-month reversal |
| `models.py` | Pooled Ridge and gradient-boosted trees refitted per origin with an inner purged validation block; round 2's cross-sectional Ridge |
| `shrinkage.py` | Round 2: Bayes-Stein (Jorion 1986) shrinkage of the historical mean |
| `blend.py` | `a * model + (1 - a) * hist`, `a` chosen on validation only; flat-mu frontier guard |
| `evaluate.py` | Error, out-of-sample R2, per-date rank IC with permutation p-value, sign hit rate |
| `experiment.py` | Walk-forward A/B on the paper harness (only mu changes) and `results/RESULTS.md` |

Dependency direction: `forecast` imports `src`, `agent.profiles` and
`paper/experiments`; none of them imports `forecast`.

## Assumptions (stated, not changed in the baseline)

- Target: simple return `P[t+21] / P[t] - 1`, the harness's holding period.
  Features use prices up to `t`; a label is usable for training only once
  `t + 21` has passed.
- Horizon: a 21-day forecast enters the annual optimizer as `12 x r21`
  (arithmetic, like the baseline's x252), not CAGR.
- Covariance: 504-day sample covariance for every mu source, so the comparison
  isolates mu. Varying the covariance is workstream 1's experiment.
- A flat mu (frontier span under 0.5%) or an unverified frontier keeps last
  month's profile target, the same rule as the paper harness; counts are
  reported.
