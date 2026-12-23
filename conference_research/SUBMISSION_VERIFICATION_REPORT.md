# Submission verification report

Paper: *True in Sample, Fragile out of Sample: Calibrated Resampling Support for
Claims in Portfolio Explanations* (Springer LNCS format). Revision of 24 December 2026.

This report is separate from the paper and is not part of the submission.

Deliverables:

- `Springer_Conference_Paper.pdf`: the compiled paper, 12 pages including references.
- `Springer_Conference_Paper_Overleaf.zip`: the complete LaTeX project (class, bibliography style, sections, tables, figures).
- `conference_abstract.txt`: the abstract as plain text.
- Sources: `springer_paper/` (LaTeX), `experiments/robust_claims/{diagram,figures,make_tables,analyse_results}.py` (figures and tables).

## 1. Summary

| Check | Result |
| --- | --- |
| Template | Official `llncs.cls` v2.25 and `splncs04.bst`, both unmodified; preamble as in `samplepaper.tex` |
| Fonts, margins | Not changed: no `\small` text, no `\vspace` tricks and no geometry changes were used to fit the page limit |
| Length | **12 pages including references** (limit: 12) |
| Abstract | 213 words (template: 150–250); 6 keywords |
| Compilation | No errors, no overfull boxes, no underfull vboxes, no undefined references or citations, no BibTeX warnings. One mild underfull line (badness 1371) remains in reference 10 because of a long URL. One class-level notice ("Unable to redefine math accent \vec") comes from `newtxmath` with `llncs` and does not affect output. |
| Visual inspection | All 12 pages were rendered and inspected after the final compile |
| Citations | 26 cited, 26 in the bibliography, one-to-one; 22 with a DOI |
| Numbers | Every number in the text and tables traced to `experiments/robust_claims/results/summary.json` |
| Tests | `pytest`: 575 passed, 1 skipped (`tests/robust_claims`: 18 passed); `python -m src.main` runs; `git diff --check` clean |
| ZIP | 19 files; extraction is byte-identical to `springer_paper/`, compiles to 12 pages and gives text identical to the delivered PDF |

## 2. Changes made in this revision

### 2.1 Modern Portfolio Theory introduced explicitly

- **Introduction.** The second paragraph now introduces MPT, citing Markowitz: weights are chosen from expected returns and covariances, trading return against risk. It explains that both inputs are estimated from one sample and that the optimiser amplifies their errors (Chopra and Ziemba, Michaud). The contributions paragraph states: "MPT is the foundation of the analysis and is not a contribution of this paper."
- **Sect. 3.1, renamed "Portfolio Construction with Modern Portfolio Theory"** (formerly "Analysis State"). It defines:
  - the expected return, variance and volatility, and Sharpe ratio of a portfolio (eq. 1: μ_p = wᵀμ, σ²_p = wᵀΣw = Σ w_i w_j Σ_ij, S_p = (μ_p − r_f)/σ_p);
  - diversification through imperfect correlation, and the risk–return trade-off;
  - the efficient frontier, GMV as its leftmost point, MS as the highest-Sharpe point, and the EW benchmark;
  - the estimated analysis A(X_t) (annualised mean and sample covariance) and the two long-only problems (eq. 2);
  - risk contributions;
  - why estimation error makes allocations, and therefore statements about them, unstable.
- **Related Work.** The first run-in heading is now "MPT and Estimation Error".
- **Abstract and keywords.** The abstract names MPT, and the keywords begin with "Modern portfolio theory".

### 2.2 Standalone paper

- No sentence depends on "the existing system" any more (checked with a text search).
- **Sect. 3.1** describes the solver directly, as SLSQP in SciPy (new reference, Virtanen et al. 2020):
  - starts from equal weights, with tolerance 10⁻¹² and at most 1,000 iterations;
  - a failed solve leaves the portfolio undefined.

  These settings match `src/optimizer.py` (lines 43–65, 105–134).
- **Sect. 3.2** gives the 1% and 40% thresholds and their meaning, and says that both were fixed before the study.
- **Sect. 3.6** states the L1 numeric check in full: numeric tokens are normalised for thousands separators and trailing zeros, then must occur among the supplied figures.
- **Disclosure of reused code.** It now appears once, in the Implementation paragraph of Sect. 4: "The optimiser and the numeric check reuse, unchanged, code from an earlier decision-support system of ours; the method, experiments and results are new."

### 2.3 Novelty

The contributions paragraph lists (i) the claim language, (ii) calibrated pipeline-bootstrap support, (iii) the three-layer verifier and (iv) the chronological evaluation. It then adds: "The bootstrap, isotonic regression and selective prediction are established; what is new is their combination into a forecast of whether an explanation claim will hold, and its out-of-sample evaluation." MPT, the bootstrap and calibration are attributed to their sources.

### 2.4 Experimental verification

| Item | Finding | Action |
| --- | --- | --- |
| **AUROC in Table 3** | Raw support; per-group AUROC is 0.858, 0.571, 0.748, 0.500 and 0.486 (`groups.SB21`). Isotonic maps are monotone within a group, so recalibration changed the group AUROCs by at most 0.016. Pooled over groups, recalibration puts the groups on one probability scale and raises the AUROC from 0.699 (raw) to 0.762 (`pooled.SB21`, `pooled.SB21+ISO`), which are the Table 2 values. "All" in Table 3 is 0.699, the raw value, so the tables are consistent. | Captions of Tables 1 and 3 now say "AUROC of raw support". The results text explains the difference. |
| **Dates** | 647 dates and 84,056 claims in total. Calibration: 327 dates and 42,456 claims, whose 252-day outcome window closes before 1 January 2000. Test: 309 dates and 40,170 claims, made from 1 January 2000 onwards. The remaining 11 dates (March–December 1999, 1,430 claims) belong to neither set. 327 + 309 + 11 = 647 and 42,456 + 40,170 + 1,430 = 84,056. | The 11 excluded dates are now stated in Sect. 4. |
| **84,056 / 40,170 / 88.8% / 44.2%** | `config.n_claims` = 84,056; `n_test` = 40,170; selective precision 0.8883 and coverage 0.4425. The abstract and introduction use "44%". | Verified, no change |
| **68.5%** | `pooled.GROUNDED.valid_rate` = 0.6853 on the 40,170 test claims (69.5% over all 84,056) | Verified; the text says "made from 2000 onwards" |
| **Overlapping windows in CIs** | Previously the intervals resampled single dates, which ignores the overlap of outcome windows of nearby dates. Diebold–Mariano tests already used a Newey–West variance with lag ℓ = ⌈H/21⌉ + 1 = 7. | `date_bootstrap` gained a `block` option, a circular moving-block bootstrap over dates. The analysis now uses block = ℓ. Three tests were added. `summary.json` was regenerated: only the interval bounds changed (they widened, for example ΔBrier against the base rate went from [0.0139, 0.0163] to [0.0130, 0.0171]), and every point estimate and p-value is unchanged. No conclusion changed: every interval that excluded zero still does, and the L = 63 variant still includes zero. |
| **Limitation of overlap** | | Sect. 6 now says that overlapping windows make the effective sample much smaller than 309 independent dates, and that block intervals and Newey–West tests allow for this but cannot remove it. It also notes that persistence with W = 504 and H = 126 is partly mechanical, because three quarters of the window is shared. |
| **Ten-stock case study** | Documented from the run configuration and dataset (see §2.5) | Sect. 4 lists the tickers, source, dates, day count and risk-free rate, and says that the stocks were chosen with hindsight, so the case is descriptive only. |
| **Negative results** | Kept: support is uninformative for return claims (AUROC ≈ 0.5); portfolio-level risk claims are weak (0.571); the 90% target was missed by 1.2 points; the L = 63 variant is indistinguishable from the proposed scorer. | No change in substance |
| **LLM evaluation** | A live run was attempted again (`llm_study run`, 20 requests, `openai/gpt-oss-120b`, temperature 0). All 20 requests were rejected as `authentication_failed`. The output is archived as `results/llm_study/attempt_20261224_authentication_failed.json` and contains no credentials. | No model results are reported. The paper says the provider rejected the credentials twice and that "the verifier is evaluated on structured claims only"; the introduction says "We evaluate structured claims, not text generated by a model." |

### 2.5 Ten-stock case study (documented, not removed)

| Item | Value | Source |
| --- | --- | --- |
| Stocks | AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, JNJ, XOM, PG | `src/config.py`, `data/raw/stock_prices.parquet` |
| Prices | Yahoo Finance adjusted close (`auto_adjust=True`), 2021-01-04 to 2025-12-31, 1,255 trading days | `src/download_data.py`, the Parquet file |
| Risk-free rate | Constant 4% a year | `src/config.py` |
| Protocol | W = 504, step 21, H ∈ {63, 126}; 30 dates (2023-01-05 to 2025-06-11); 3,900 claims | `configurations/system10.json`, `summary.json` |
| Result | ff10 calibration maps applied without refitting: Brier 0.242 (truth only) to 0.160; AUROC 0.761 | `summary.json` (`system10.h126`) |

### 2.6 Figures

- **Fig. 1, framework.** Redrawn as three bands.
  - **Deterministic pipeline (blue):** historical data → MPT analysis (frontier with GMV, MS and EW) → portfolios (small weight bars for EW, GMV and MS) → typed claims C_t → bootstrap with re-optimisation (resample strips, support grid) → isotonic calibration with τ_G.
  - **Language model and verifier:** a dashed orange box for the language model, then L1 numeric, L2 semantic and L3 robustness. The arrows are labelled with what flows between stages (figures, facts, C_t, ρ, g_G and τ_G).
  - **Explanation:** example outputs that are rejected (fails L1 or L2), stated (p̂ ≥ τ_G) and qualified (p̂ < τ_G, with a qualifier written in code).

  The caption states the colour key and that the glyphs and sentences are illustrative.
- **Figs. 2 and 3.** Only their heights were reduced, and the Fig. 2 caption now explains the binning. The data are unchanged.
- All figures are vector PDFs drawn at the LNCS text width (122 mm), and their colours do not depend on colour alone: each series has its own marker and line style. They were inspected after rendering, with no overlapping or cropped labels.

### 2.7 Writing

- **British spelling.** The text, captions and tables use optimise, analyse, generalise and recalibrate. "Center for Research in Security Prices" keeps its proper-name spelling.
- **Abbreviations.** Each is defined at first use in the body: MPT, GMV, MS, EW, SLSQP, CRSP, SB, ECE, AUROC (receiver operating characteristic), AURC, iso. and DM.
- **Variables.** Each is defined where it is introduced: N, w, μ, Σ, r_f, μ_p, σ_p, S_p, X_t, A(X_t), 𝒲, c_{p,i}, φ, Φ, C_t, B, L (mean block length, now defined in Sect. 3.3), D_φ, ρ, Y_H, H, W, g_G, p̂, τ_G, α and ℓ.
- **Fewer exploratory results.** The exploratory hybrid scorer is now one clause in the results ("chosen after seeing these results … needs confirmation on other data"), and the Limitations section no longer repeats it.
- **AI-assistance statement.** It is kept in the Implementation paragraph: "The analysis code and the text of this paper were drafted with the assistance of an AI coding assistant (Claude Code, Anthropic)."

## 3. Formatting compliance

| Item | Status |
| --- | --- |
| Class, style | `llncs.cls` v2.25 and `splncs04.bst` from the supplied package, unmodified |
| Preamble | T1, `newtxtext`, `newtxmath`, URLs in blue roman type, as in `samplepaper.tex` |
| Title, running heads | `\titlerunning`, `\authorrunning` ("S. Arora et al.") |
| Headings | Two numbered levels; run-in headings use `\subsubsection` |
| Equations | Three, all numbered and referenced: (1) MPT quantities, (2) GMV and MS problems, (3) support |
| Floats | Table captions above, figure captions below; every float is referenced in the text; `\Description{}` alt text on all three figures |
| References | Numeric, `splncs04`, sorted |

## 4. References

- 26 entries, each cited, and each cited key has an entry.
- **New entry:** `virtanen2020scipy` (SciPy 1.0, Nature Methods 17(3):261–272, 2020, DOI 10.1038/s41592-019-0686-2). It was checked against Crossref for title, the first three authors, volume, issue, pages and year. It is cited for SLSQP in SciPy.
- The other 25 entries are unchanged from the previous verification (see `REFERENCE_VERIFICATION_REPORT.md`, which now also lists the new sentence-to-source checks: MPT → Markowitz; EW benchmark → DeMiguel et al.; "support is a frequency, not a probability" → Efron et al. 1996).
- No reference was added from memory, and the journal manuscript is not cited.

## 5. Mathematical consistency

- **Eq. (1)** is the standard set of MPT definitions. **Eq. (2)** uses the constraint set 𝒲 (fully invested, 0 ≤ w_i ≤ 1), which matches the SLSQP constraints in `src/optimizer.py`.
- **Moments:** 252 × the arithmetic mean, and the sample covariance (denominator W − 1) × 252, as in `robust_claims/analysis.py:80–87`.
- **Risk contributions:** c_{p,i} = w_{p,i}(Σ̂w_p)_i / σ²_p, which sum to one; this is `risk_contributions` in `robust_claims/analysis.py`.
- **Inference:** the Newey–West lag ℓ = ⌈H/21⌉ + 1 gives 7 for H = 126; `dm.lag` = 7 in `summary.json`.
- **Selective threshold:** τ_G is the smallest threshold whose calibration-period precision is at least 1 − α, with α = 0.1. The τ_G values in Table 3 (0.541 and 0.728) are those in `summary.json`.

## 6. Standalone reproducibility

A reader can reproduce the method from the paper alone:

- data and vintage, with SHA-256 freezing;
- window, step and horizons;
- the estimators and the optimisation problems with solver settings;
- the 14 templates (Table 1) and their thresholds;
- the resampling schemes, with B and L;
- the outcome definitions;
- the calibration split and the threshold rule;
- the metrics and inference.

The code path is documented in `REPRODUCIBILITY_GUIDE.md`, which now also describes the ten-stock dataset and the figures-only command.

## 7. Requires author action

1. **Disclosure of interests.** The template requires competing interests to be declared, or their absence stated, in a `credits` environment. None was provided, so none was written. Page 12 has room for about four lines.
2. **AI-assistance statement.** Adjust the wording to each author's actual use and the venue's policy; do not remove it while it remains true.
3. **ORCID iDs, authorship and affiliation.** Confirm all of them for this paper.
4. **Concurrent submission.** The journal manuscript is not cited. Declare it where the conference or journal policy requires.
5. **Anonymisation.** If the venue is double-blind, remove the author block and change "an earlier decision-support system of ours" to neutral wording.
6. **Venue.** Confirm the page limit (12 pages including references was assumed) and any required statements, such as data or code availability.
7. **Overleaf.** The paper was compiled with Tectonic 0.17.0 (XeTeX). Compile once on Overleaf with pdfLaTeX and confirm it is still 12 pages.
8. **LLM study.** To evaluate generated explanations, provide a valid `GROQ_API_KEY` in `.env` and run `python -m experiments.robust_claims.llm_study run` then `score`. The paper would then need a new results paragraph within the page limit.

## 8. Files changed in this revision

- **Paper:**
  - `springer_paper/sections/*.tex` (all seven);
  - `springer_paper/references.bib` (SciPy added);
  - `springer_paper/tables/{scorers,kinds,groups}.tex` (regenerated);
  - `springer_paper/figures/*.pdf` (regenerated);
  - `springer_paper/README.md`.
- **Code:**
  - `robust_claims/calibration.py` (`date_bootstrap(..., block=1)`);
  - `tests/robust_claims/test_robust_claims.py` (block-bootstrap tests);
  - `experiments/robust_claims/analyse_results.py` (block = ℓ);
  - `experiments/robust_claims/make_tables.py` (captions);
  - `experiments/robust_claims/figures.py` (heights);
  - `experiments/robust_claims/diagram.py` (new Fig. 1).
- **Results:**
  - `experiments/robust_claims/results/summary.json` (interval bounds only);
  - `results/llm_study/attempt_20261224_authentication_failed.json` (new).
- **Documents:**
  - `Springer_Conference_Paper.pdf`;
  - `Springer_Conference_Paper_Overleaf.zip`;
  - `conference_abstract.txt`;
  - `EXPERIMENTAL_RESULTS.md`;
  - `REPRODUCIBILITY_GUIDE.md`;
  - `REFERENCE_VERIFICATION_REPORT.md`;
  - `JOURNAL_VS_CONFERENCE_DIFFERENTIATION.md`;
  - this report.
