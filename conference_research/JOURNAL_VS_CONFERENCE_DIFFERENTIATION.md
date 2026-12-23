# Journal vs conference paper: differentiation

**Journal manuscript (under review):** *Language Model Explanations of Portfolio
Optimisation with Deterministic Numerical Verification: A Decision-Support
Framework* (Arora, Bansal, Rani, Cheema, Rana).

**Conference paper:** *True in Sample, Fragile out of Sample: Calibrated
Resampling Support for Claims in Portfolio Explanations*.

## Comparison

| Aspect | Journal | Conference |
| --- | --- | --- |
| Research question | How can an LLM explain optimised portfolios without misstating figures? | Which true statements about an estimated portfolio will still hold later, and can this be predicted when the explanation is written? |
| Notion of correctness | A figure is correct if it appears in the computed facts (numeric traceability) | A claim is valid if it persists (allocation) or is realised (risk, return) over the next H days; in-sample truth is necessary, not sufficient |
| Formal object | Fact catalogue with IDs; numeric-token subset check | Closed language of 14 typed claim predicates, evaluated on the estimate, on resamples and on the future |
| Method | Deterministic engine, profiles, allocation, fact selection by LLM, numeric guardrail, multi-stage review | Pipeline bootstrap support (full re-optimisation per draw), isotonic recalibration on an earlier period, per-group statement thresholds, three-layer verifier (numeric, semantic, robustness), Python-written qualifiers |
| Use of the bootstrap | Diagnostic of weight stability for max-Sharpe portfolios (B = 300) | Support score per claim, calibrated against and tested on later outcomes; compared with six alternative schemes |
| Data | 10 hand-picked US large caps, Yahoo Finance, 2021–2025 | 10 and 30 Fama–French industry portfolios, daily, 1970–2026 (survivorship-free, frozen with checksums); the 10 stocks only as a transfer case |
| Evaluation | In-sample portfolios; walk-forward vs 1/N 2023–2025; covariance and forecast studies; 15-question LLM comparison (U0/U1/G) | 84,056 claims on 647 dates; chronological calibration/test split at 2000; Brier, log loss, ECE, AUROC, AURC; moving-block CIs over dates and Diebold–Mariano tests (both allow for overlapping outcome windows); robustness over horizon, window, universe, subperiod and draws |
| Main findings | Grounded prose 100% figure-attributable; no optimised portfolio beat 1/N; max-Sharpe weights unstable | 31.5% of in-sample-true claims made from 2000 onwards failed after six months; recalibrated support beats base-rate and truth-only scorers; selective statement raises validity of stated claims from 68.5% to 88.8% at 44% coverage; support is uninformative for return claims |
| LLM role | Core: selects fact IDs and writes validated answers | Peripheral: model claims pass through the verifier; the live study was not run (credentials rejected), so no model results are reported |
| Code | `src/`, `agent/`, `api/`, `review/` | New `robust_claims/` package and `experiments/robust_claims/`; reuses `src.optimizer` and two thresholds from `agent.profiles` unchanged |

## What the conference paper reuses, and how it says so

The journal manuscript is **not cited** in the conference paper, at the authors'
request, because its publication is uncertain. The paper describes the reused
system as "an earlier decision-support system of ours".

- The paper is self-contained: Sect. 3.1 states the MPT problems, the SLSQP
  solver settings and the constraints directly, and Sect. 3.6 states the numeric
  check in full, so a reader needs no other paper to reproduce the method.
- The reuse is disclosed once, in the Implementation paragraph of Sect. 4: "The
  optimiser and the numeric check reuse, unchanged, code from an earlier
  decision-support system of ours; the method, experiments and results are new."
- The concentration (40%) and material-weight (1%) thresholds come from that
  system's diagnostics; the paper states that both were fixed before the study.
- Results that exist only in the journal manuscript were removed rather than
  left without a source: the Sharpe comparison (1.52 vs 1.05 in sample, 1.43 vs
  1.92 walk-forward), the PG/JNJ failure case and the bootstrap
  weight-stability diagnostic.

## Duplicate publication and self-plagiarism

- **Overlap in results:** none. Every table and figure in the conference paper
  comes from new runs on new data (`experiments/robust_claims/results/`).
- **Overlap in text:** the conference text was written from scratch. No
  paragraph, figure or table was copied from the journal manuscript. Shared
  standard definitions (long-only GMV and maximum-Sharpe problems) are written
  in different notation and cited.
- **Disclosure:** the paper no longer cites the journal manuscript. It states
  that it builds on the authors' earlier system and reuses its engine. Where the
  venue asks for related or concurrent submissions in the submission form or to
  the programme chairs, declare the journal manuscript there.
- **Concurrent review:** check the journal's and the conference's policies on
  related concurrent submissions. Because the conference paper addresses a
  different question with different data and results, it is a distinct
  contribution, but the editors should be informed if either policy asks for it.
- **Authorship:** the author block was copied from the journal and has not been
  confirmed for this paper (see `springer_paper/README.md`).

## Residual overlap risks

1. Both papers describe the same software system. A reviewer who knows the
   journal may see the conference paper as its sequel. The distinct research
   question, data and results address this; declaring the journal submission
   where required addresses the rest.
2. If the journal is accepted first, consider citing it in the camera-ready
   version of the conference paper.
