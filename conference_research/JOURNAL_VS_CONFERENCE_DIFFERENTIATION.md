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
| Evaluation | In-sample portfolios; walk-forward vs 1/N 2023–2025; covariance and forecast studies; 15-question LLM comparison (U0/U1/G) | 84,056 claims on 647 dates; chronological calibration/test split at 2000; Brier, log loss, ECE, AUROC, AURC; date-clustered CIs and Diebold–Mariano tests; robustness over horizon, window, universe, subperiod and draws |
| Main findings | Grounded prose 100% figure-attributable; no optimised portfolio beat 1/N; max-Sharpe weights unstable | 31.5% of in-sample-true claims made from 2000 onwards failed after six months; recalibrated support beats base-rate and truth-only scorers; selective statement raises validity of stated claims from 68.5% to 88.8% at 44% coverage; support is uninformative for return claims |
| LLM role | Core: selects fact IDs and writes validated answers | Peripheral: model claims pass through the verifier; the live study was not run (credentials rejected), so no model results are reported |
| Code | `src/`, `agent/`, `api/`, `review/` | New `robust_claims/` package and `experiments/robust_claims/`; reuses `src.optimizer` and two thresholds from `agent.profiles` unchanged |

## What the conference paper reuses, and how it says so

- The optimisation engine (`src.optimizer` SLSQP routines) is reused unchanged
  as infrastructure. The paper says so in Section 3 and cites the journal.
- The concentration (40%) and material-weight (1%) thresholds come from the
  journal system's diagnostics. The paper says so where the claim language is
  defined.
- The journal's Sharpe comparison (maximum Sharpe 1.52 vs equal weight 1.05 over
  the full 2021–2025 sample; 1.43 vs 1.92 in its 2023–2025 walk-forward test)
  and its failure case (PG named as the largest holding with its correct weight,
  when JNJ is larger) are quoted as motivation and attributed to the journal. They are not presented as new results.
- The journal's numeric check is layer L1 of the new verifier and is attributed
  to it. L2 and L3 and the whole calibration study are new.
- The Related Work section states that the journal used a stationary bootstrap
  for weight stability, and explains how the new use differs.

## Duplicate publication and self-plagiarism

- **Overlap in results:** none. Every table and figure in the conference paper
  comes from new runs on new data (`experiments/robust_claims/results/`).
- **Overlap in text:** the conference text was written from scratch. No
  paragraph, figure or table was copied from the journal manuscript. Shared
  standard definitions (long-only GMV and maximum-Sharpe problems) are written
  in different notation and cited.
- **Disclosure:** the conclusion has a disclosure paragraph that cites the
  journal manuscript as under review. If the venue is double-blind, that citation
  must be anonymised as the venue requires and disclosed to the programme
  chairs.
- **Concurrent review:** check the journal's and the conference's policies on
  related concurrent submissions. Because the conference paper addresses a
  different question with different data and results, it is a distinct
  contribution, but the editors should be informed if either policy asks for it.
- **Authorship:** the author block was copied from the journal and has not been
  confirmed for this paper (see `springer_paper/README.md`).

## Residual overlap risks

1. Both papers describe the same software system. A reviewer who knows the
   journal may see the conference paper as its sequel. The disclosure and the
   distinct research question address this.
2. The PG/JNJ failure case appears in both. In the conference paper it is a
   one-sentence motivation and a verifier test, attributed to the journal.
3. If the journal is accepted first, update `arora2026` with its publication
   details, and the "under review" wording in the disclosure paragraph.
