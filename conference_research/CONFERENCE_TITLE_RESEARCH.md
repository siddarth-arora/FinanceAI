# Conference title research

The conference paper must not reuse the project name "FinanceAI" or the journal
title (*Language Model Explanations of Portfolio Optimisation with Deterministic
Numerical Verification: A Decision-Support Framework*). The title should name
the new contribution: claims that are true for an estimated portfolio may not
hold later, and resampling support, once calibrated, predicts which will.

## Candidates

| # | Candidate | Accuracy | Distinct from journal | Searchability | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | **True in Sample, Fragile out of Sample: Calibrated Resampling Support for Claims in Portfolio Explanations** | High | High | High (*calibrated*, *resampling*, *portfolio explanations*) | **Selected.** The first clause states the empirical finding; the second names the method and object. |
| 2 | Bootstrap-Qualified Claims: Calibrating the Out-of-Sample Reliability of Explanations for Mean–Variance Portfolios | High | High | Medium | "Bootstrap-qualified" is a coined term readers would have to learn. |
| 3 | Beyond Numerical Grounding: Calibrated Robustness of Language-Model Claims about Optimised Portfolios | Medium | Medium | High | Puts the journal's method at the front of the title; the main study scores every claim, not only model-written ones. |
| 4 | Should This Be Said? Stability-Aware Verification of Explanations for Mean–Variance Portfolios | Medium | High | Low | A question title, and "stability" is vaguer than "calibrated support". |
| 5 | Resampling Support as Evidence: Calibrated Claim Qualification for Explainable Portfolio Optimisation | High | High | Medium | Accurate but abstract; does not convey the negative result. |
| 6 | Which Portfolio Explanations Survive? A Walk-Forward Study of Claim Validity and Calibrated Bootstrap Support | High | High | Medium | Puts the study first and the method second; long. |

## Why candidate 1

- It does not imply that the paper's live LLM study succeeded. That study was
  not run, and the evaluation scores every in-sample-true claim. Candidate 3
  would overstate the LLM part.
- It keeps the finding (most claims are true in sample, many fail later) and the
  method (calibrated resampling support) in one line.
- The running head, *Calibrated Resampling Support for Portfolio Explanation
  Claims*, fits the LNCS limit.

## Searches (22 December 2026)

| Query | Result |
| --- | --- |
| `"True in Sample, Fragile out of Sample"` | No paper with this title. The results are general discussions of in-sample vs out-of-sample performance (trading blogs, Eurostat glossary, Inoue–Kilian on predictability tests). |
| `calibrated bootstrap support claims portfolio explanation language model verification` | No portfolio-specific work. Nearby: conformal claim filtering (Mohri & Hashimoto 2024, cited; Rubin-Toles et al. 2025, cited), DAVinCI attribution and verification (arXiv 2604.21193), bootstrap calibration of activation oracles (arXiv 2605.26045), a conceptual paper on "evidence-licensed claims" (arXiv 2606.31273). None scores claims about an estimated portfolio by resampling the analysis or calibrates against future validity. |
| `"bootstrap-qualified"`, `"resampling-qualified"` (earlier in the session) | No conflicting use in finance or explainability. |
| `"ReQual"` (earlier, as a possible short name) | Only an unrelated laboratory name; short name dropped. |

These searches show only that the title is not already taken in the indexed
literature. They do not show that the idea is globally novel, and the paper
makes no such claim. Its contribution is stated against the cited related work.
The three 2026 arXiv items above were seen only as search results; they were
not read in full and are not cited.
