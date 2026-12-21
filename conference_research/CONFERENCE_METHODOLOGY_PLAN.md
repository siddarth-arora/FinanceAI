# Conference Methodology Plan

Written before the main experiments were run; section 10 records the deviations
made during implementation.

## 1. Three candidate directions

### P1. Semantic (relational) verification of LLM portfolio explanations
* **Gap.** Numeric grounding admits a correct figure attached to a wrong
  superlative or comparison (the journal's own failure case).
* **Hypothesis.** A typed claim language checked against the analysis catches
  relational errors that numeric grounding misses.
* **Method.** Claim schema; model reports claims; deterministic truth check.
* **Difference from journal.** Adds a semantic layer to the same pipeline.
* **Feasibility/data.** High; same data. **Testability.** Fault injection is
  correct by construction, so it demonstrates rather than tests.
* **Risk.** Reviewers would see an incremental extension of the journal's
  verifier (redundant-publication risk) and a near-tautological evaluation.

### P2. Resampled, stability-aware portfolio construction
* **Gap.** Max-Sharpe weights are unstable (journal Fig. 7).
* **Hypothesis.** Bagged/resampled frontiers improve out-of-sample Sharpe.
* **Method.** Michaud-style resampled efficiency, bootstrap-robust optimisation.
* **Difference.** Changes the optimiser rather than explanation.
* **Risk.** Novelty is low (Michaud 1998; Scherer 2002; recent bootstrap robust
  optimisation, arXiv 2510.12725); AGENTS.md forbids random-portfolio frontiers in
  the baseline; the journal already showed estimation error dominates.

### P3. Resampling-calibrated support for explanation claims (selected)
* **Gap.** Grounded and fact-checking systems (numeric grounding, table fact
  verification, conformal factuality) treat a claim as correct if it matches a
  fixed reference. Claims about an *estimated* portfolio ("energy is the largest
  holding", "the minimum-variance portfolio is less volatile than equal
  weighting") are statements about a noisy sample; whether they are still true
  next quarter is a different, measurable question no prior work addresses.
* **Hypotheses.**
  H1 In-sample truth is a poor proxy for out-of-sample validity, and validity
  differs sharply by claim family (allocation, risk, return).
  H2 The share of pipeline-bootstrap resamples in which a claim holds
  (resampling support) discriminates claims that will remain valid from those
  that will not (AUROC > 0.5 within families).
  H3 Raw support is miscalibrated (overconfident, by analogy with phylogenetic
  bootstrap support); isotonic recalibration fitted on an earlier period yields
  calibrated probabilities that beat truth-only and family-base-rate baselines
  out of sample (Brier, log loss, ECE).
  H4 Stating only claims above a calibration-chosen threshold raises the
  out-of-sample precision of stated claims at an acceptable coverage.
  H5 A language model, asked to explain the analysis, makes claims whose
  support and validity are heterogeneous; the verifier flags the fragile ones.
* **Difference from journal.** New problem (temporal/statistical reliability of
  claims rather than numeric traceability), new formal object (claim language
  with support and validity), new data (60 years of survivorship-free industry
  portfolios), new evaluation (calibration and selective prediction against
  realised outcomes), new LLM experiment.

### Weighted selection (scores 1-5)

| Criterion (weight) | P1 | P2 | P3 |
| --- | --- | --- | --- |
| Novelty (30%) | 2 | 2 | 5 |
| Rigor (25%) | 3 | 4 | 4 |
| Feasibility (20%) | 5 | 4 | 4 |
| Testability (15%) | 2 | 4 | 5 |
| Conference relevance (10%) | 4 | 3 | 5 |
| **Weighted** | **3.05** | **3.30** | **4.55** |

P3 is selected. P1's semantic check is retained as one layer of P3, where it is
necessary but not the contribution.

## 2. Problem statement and objectives

Given an analysis A(X) estimated on window X and a set of claims true in A(X),
assign each claim a probability that it will still be valid after H trading
days, using only information available at the time of the claim, and decide
which claims to state plainly and which to qualify. Objectives: (O1) define a
claim language whose claims are evaluable on any analysis; (O2) define the
resampling support and its calibration; (O3) measure out-of-sample validity on
decades of data; (O4) compare against fair baselines and ablations; (O5) apply
the verifier to model-written explanations.

## 3. Mathematical formulation

* Window X in R^{W x N} of daily simple returns, risk-free series f.
  A(X) = (mu_hat, Sigma_hat, r_f, {w_p}) with p in {EW, GMV, MS}, estimated by
  the baseline estimators and optimiser.
* Claim phi: predicate phi(A) in {0, 1, undefined}. Families: allocation
  (weights), risk (volatility orderings, largest risk contributor, GMV below
  every asset), return (mean and Sharpe orderings, beating the risk-free rate).
* Catalogue C(X) = {phi : phi(A(X)) = 1}.
* Support: rho_S(phi) = mean_b 1[phi(A(X*_b))] over draws where phi is defined,
  X*_b ~ S(X) for scheme S (stationary block bootstrap with mean block L,
  i.i.d. bootstrap, Gaussian parametric, chronological halves).
* Validity at horizon H: allocation claims -> persistence
  y = phi(A(X_{t+H})) on the window ending at t+H-1; risk/return claims ->
  realisation y = phi(A_real) where A_real has the realised moments of
  [t, t+H) and the weights fixed at t.
* Calibration map g_G: isotonic regression of y on rho within group G
  (family x level), fitted on claims whose outcomes are known before the test
  period. Probability p(phi) = g_G(rho(phi)).
* Selective statement: tau_G = min{tau : precision_calib(p >= tau) >= 0.9};
  state if p >= tau_G, otherwise qualify with the measured support.

## 4. Algorithm (per rebalance date t)

```
A <- analyse(X[t-W:t])                       # baseline estimators + SLSQP
C <- catalogue(A)                            # all true claims
for scheme S: for b in 1..B:
    A*_b <- analyse(S(X[t-W:t]))             # full re-optimisation
    M[b, phi] <- phi(A*_b)
rho_S <- column means of M over defined draws
for H in {63,126,252}:
    y_H[phi] <- phi(A(X[t+H-W:t+H])) if allocation else phi(A_real[t:t+H])
```

## 5. Data
* Primary: Kenneth French 10 industry portfolios, value-weighted, daily, with the
  daily one-month T-bill return (1970-2026); robustness: 30 industries and a
  252-day window. Snapshot frozen with SHA-256 manifest (the library revises).
* Case study: the system's frozen 10-stock dataset (2021-2025, 4% risk-free).

## 6. Experimental design
* Window W = 504, monthly step 21, horizons 63/126/252 (main 126).
* Calibration: claims whose 252-day outcome window closes before 2000-01-01;
  test: claims made 2000-01-01 onwards.
* Baselines: truth-only verifier (p = 1), family base rate, half-split
  consistency, i.i.d. and Gaussian bootstraps; every resampling score also
  recalibrated, so baselines get the same treatment as the proposal.
* Ablations: block length (5/21/63), no re-optimisation, number of draws
  (10-200), horizon, window, universe size.
* Metrics: Brier, log loss, ECE, AUROC, area under risk-coverage, selective
  precision/coverage.
* Statistics: date-clustered bootstrap intervals (2,000 reps); Diebold-Mariano
  on per-date Brier with Newey-West lag ceil(H/21)+1.
* LLM study: gpt-oss-20b at 20 test dates, typed claims, three-layer verification.

## 7. Limitations expected
Bootstrap support assumes stationarity within the window, so it cannot see
regime change; outcome labels for overlapping horizons are dependent; claims
within a date are dependent; the claim language is closed; the LLM study is
small and single-model; industry portfolios are not the stocks retail users hold.

## 8. Reproducibility
Fixed seeds through `SeedSequence(seed, date index, scheme index)`; frozen data
snapshot with checksums; configs in `experiments/robust_claims/configurations`;
every number in the paper is read from `experiments/robust_claims/results`.

## 9. Codebase plan
* New package `robust_claims/` (analysis, claims, resampling, scoring, outcomes,
  calibration, verifier, data). Reuses `src.optimizer`, `agent.profiles`
  thresholds, `agent.guardrails._numbers`, `agent.provider.GroqExplainer`.
  Nothing in `src/` or `agent/` changes (AGENTS.md boundaries).
* Experiments in `experiments/robust_claims/` (fetch, run, analyse, figures, LLM
  study); tests in `tests/robust_claims/`.
* Completion criteria: tests pass; full suite passes; all four runs complete;
  every paper number regenerated by `analyse_results.py` / `llm_study.py score`.

## 10. Deviations recorded during implementation
See `EXPERIMENTAL_RESULTS.md` section "Deviations".
