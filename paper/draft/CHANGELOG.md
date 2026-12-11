# Changelog: revision 3, scientific and verification audit (11 December 2026)

This revision removes software quality-assurance statistics, audits the manuscript
against the code and recorded results, and audits every reference. It does not
change any scientific result. The negative finding stays: no optimised portfolio
beat 1/N on a risk-adjusted basis out of sample.

**Build status.**

- The PDF is 29 pages (previously 30).
- It compiles with 0 overfull boxes and no undefined references or citations.
- All 29 pages were rendered and inspected.
- `verify_claims.py` finds 59/59 checked figures. All tables regenerate from
  artifacts; only Table 5 changed, by the minus-sign fix.

| Area | Change |
| --- | --- |
| Acknowledgements | Section and comment block deleted. No heading is left behind and nothing moved elsewhere in the paper. A disclosure statement and per-publisher placement are in `SUBMISSION_AI_DISCLOSURE.md` (disclosure is mandatory at IEEE, Elsevier and Springer Nature for generative drafting) |
| Abstract | Grounding claim corrected: the check discards model-written text with unsupported figures, and 84.5% refers to the same model given the same results without checks. Now 217 words |
| §1 Introduction | "enforced by automated tests" and "tested engine" removed; architecture stated as a read-only copy with no operation that alters a financial quantity; contribution 4 reframed as an evaluation, not a test count; "every number" scoped to portfolio figures |
| §2 Related Work | Claims realigned with the sources' abstracts. Weber et al.: "EU AI Act" removed. Ji vs Huang taxonomies separated. Kang & Liu limited to their reported findings. Nie et al.: category list corrected. FinMem: "risk profile" → "configurable character profile". FinQA/FinanceBench wording made precise. Huang et al. now cited for the limits of retrieval. IBM described as an experimental CPLEX-based service |
| §3.1 | "never access the network" scoped to computation |
| §4 | Network claim scoped to the computation and decision layers, with the explanation layer's two outbound requests named. Other corrections to match the code: Eq. 10 symbol M; first frontier point; growth bucket; tool-call rejection; provider citation trimming and allocation-citation repair; retry behaviour; concept floor; catalogue size (130) and news facts. Orchestration-library sentence removed |
| §5.2 | Stress-test and review-benchmark protocol replaced by one sentence pointing to supplementary material. New numerical-consistency protocol. Model configuration: gpt-oss-20b for the comparison, gpt-oss-120b for the supplementary review |
| §6.3 | Rewritten around attribution, traceability, grounded vs ungrounded answers, the computation/explanation separation, the detection mechanism (Eq. 12 as set inclusion) and its semantic limits. States that no answer was rejected in the live run, so the run shows traceability rather than interception |
| Table 4 | Panels B (stress test) and C (review benchmark) removed and moved to `SUPPLEMENTARY_EVALUATION.md`. Simplified single panel; every value recomputed from `llm_scores.json` and `llm_manual_annotation.json` |
| §6.4–6.5 | Old §6.5 (timings, test counts, latency) deleted. Numerical-consistency paragraph merged into §6.4. Table 6 keeps only mathematical rows and is renamed "Numerical consistency of the portfolio optimisation framework" |
| Table 7 | "Yes, enforced by tests" → "Architecturally separated"; "Fixed dataset, 558 tests" → "Fixed historical dataset; reproducible method" |
| §7 Conclusion | Review score (19/30) and "computationally inexpensive" removed; the third conclusion now concerns exact reproduction and consistent allocations |
| Appendix A | IC test stated as one-sided, with 2,000 permutations (matches `forecast/evaluate.py`) |
| Appendix B | "Deterministic validation" paragraph renamed "Consistency of reported results"; LangGraph removed; models and limitations updated; supplementary-material pointers added |
| Bibliography | 56 entries (`langgraph` removed as uncited). DOIs added to 34 entries; issue numbers added (SciPy, NumPy, Wilmott volume); Rashkin DOI set to the issue version (coli_a_00486); ReAct arXiv id added; Kraft institution expanded; IBM source replaced (dead API page → IBM methodology PDF); Bloomberg URL → PR Newswire distribution (bloomberg.com returns 403); Morningstar article author and date added; two title capitals protected |
| Tables | `make_tables.py` typesets negative adjustments with a minus sign |
| Scripts | `verify_claims.py`: timing, latency, stress and review claims removed; Table 6, Table 8 earlier-run and Table 4 count checks added (59 checks). `count_words.py`: end marker moved to `\bibliographystyle` |
| New files | `REFERENCE_VERIFICATION.md`, `CODE_VERIFICATION.md`, `SUPPLEMENTARY_EVALUATION.md`, `SUBMISSION_AI_DISCLOSURE.md`. `REPRODUCIBILITY.md` and `evidence_notes.md` mappings updated |

## Discrepancies found and how they were resolved

1. **Eq. 10, definition of M.** The text said "M in whole cents/paise", but Eq. 11 multiplies by 100. Code: M is in currency units with at most two decimals. Text corrected; Eq. 11 and its remainder sum (fewer than N units) are confirmed correct.
2. **Absolute network claim** ("only the acquisition procedure accesses the network"). Scoped to the computation and decision layers; the hosted-inference and optional news requests are named.
3. **First frontier point, growth bucket, tool-call limit, citation trimming and allocation repair, retry rule, concept floor, catalogue contents.** Corrected to match the code (see `CODE_VERIFICATION.md`).
4. **IC permutation test** was not described as one-sided. Corrected.
5. **Abstract** overstated the verifier (it does not reject "any explanation") and mislabelled the 84.5% comparison. Corrected.
6. **Literature claims beyond their sources:** Weber (EU AI Act), Huang (taxonomy), Kang (reduce-not-remove), Nie (categories), FinMem (risk profile). Reworded to match the abstracts.
7. **IBM reference** pointed to an API page that now returns 404. Replaced by IBM's own methodology document, which supports the CPLEX and risk–return statements; the text now says "experimental".
8. **"Every number" claims** scoped to portfolio figures, since news headlines are quoted facts.
9. **Uncited `langgraph` entry** removed.

## Items that could not be verified

- **Earlier-run environment** (macOS, Python 3.13, SciPy 1.18), Appendix B: recorded only in the README and the old manuscript. The earlier-run numbers in Table 8 do match `paper/results/portfolio_results.json`.
- **gpt-oss-20b run date** ("before 5 December 2026"): the artifacts carry no timestamp.
- **Model-mode review results** (19/30, etc.): README only; no per-case file. They are no longer in the paper; see `SUPPLEMENTARY_EVALUATION.md` S2.2.
- **Annotation judgements** in Table 4 rows 5–9: single annotator, no inter-rater agreement (stated in §5.2). The file asks the authors to re-check.
- **Live LLM comparison** cannot be repeated exactly, because hosted outputs vary at temperature 0.
- **References** ([24], [27], [36], [51], [55] and others): see the "Items not fully verified" list in `REFERENCE_VERIFICATION.md`. These cover RiskMetrics λ = 0.94 in the 1996 text, Memmel's primary source, Holm's issue number, Jorion's end page and the partly read Bloomberg release. Full texts of foundational papers were not re-read.
- **Venue AI policy:** no target venue was named.

## Final checklist

- [x] AI acknowledgement removed from the paper; accurate disclosure prepared separately; no false "no AI" statement
- [x] Software test counts, pass rates, timings and latencies removed from the paper (PDF text search: no "558", "40/40", "19/30", "pytest", "Claude", "Anthropic", "Acknowledg")
- [x] Scientific results kept: JK–Memmel, DM/HLN, LW2011, Holm, walk-forward, bootstrap, R²_OOS, IC, p-values
- [x] Negative finding (no optimised portfolio beat 1/N) kept in the abstract, §6.2 and §7
- [x] Equations 1–19 checked against the code; Eq. 10 corrected
- [x] Every retained figure traced to an artifact (verify_claims 59/59; Table 4 recomputed; Table 8 earlier run matched; comparison example re-run)
- [x] All 56 references checked for identity; claims checked against abstracts; corrections applied; report kept outside the paper
- [x] Author placeholders, captions, figures and the removal of GUI screenshots preserved
- [x] Compiled: 29 pages, 0 overfull boxes, no undefined references; every page rendered and inspected
- [ ] Authors: choose the venue and place the AI-use statement; confirm the reference items listed above; archive the per-case model-mode review results if they will be cited

---

# Changelog: editorial revision 2 (11 December 2026)

Presentation-only revision. No equation, symbol definition, numerical result, experimental setting or method changed: `experiments/verify_claims.py` still finds all 60 checked figures, and every table row is generated from the same result files. The PDF is 30 pages and compiles with no overfull boxes or unresolved references.

| Section | Change |
| --- | --- |
| Title block | "Draft of 11 December 2026" removed (`\date{}`), spacing below the title tightened; author placeholders unchanged |
| Abstract | Rewritten in six moves (background, problem, solution, method, findings, contribution), ~205 words. No tools, providers, node/request/test counts. Keeps two findings: no optimised portfolio beat 1/N risk-adjusted out of sample, and 100% vs 84.5% traceable figures, with the qualitative-error caveat and a historical-performance statement. Keywords: "walk-forward evaluation" → "out-of-sample evaluation"; "decision support systems" → "financial decision support systems" |
| Captions | All 8 figure and 8 table captions cut to one-line titles. Their content moved into the text: Fig. 1 stage description and shading convention (end of §1); Fig. 2 rows (§4.1); Fig. 3 period, ×10², units, NVDA 52.2% volatility, framed diagonal, symmetric scale, ticker order (§4.2); Fig. 4 elements and panel (b) (end of §4.2, §6.1); Fig. 5 outcomes (§4.4); Fig. 6 log scale, end labels, panels (§6.2); Fig. 7 box/whisker definitions, B = 300, block 21 (§5.1, §6.2); Fig. 8 panels and intervals (App. A); Table 1 definitions (§3.1); Table 2 units, N_eff, low = GMV (§6.1); Table 3 period, abbreviations, Panel B design caveat (§6.2), units now in column heads; Table 4 panel descriptions (§6.3); Table 5 decimals, "Other five" (§6.4); Table 6 timing protocol (§6.5); Table 7 column key, N/D, n/a, MVO/CVaR/RP/B–L (§6.6); Table 8 earlier-run environment (App. B) |
| §1 | Opening and "MPT is simple to state" rephrased; "written development contract" → "design constraint, enforced by automated tests"; contribution 2 no longer names LangGraph; test count removed from contribution 4 |
| §3.1 | yfinance, Parquet, "script", "snapshot", "result files" replaced by acquisition procedure / fixed historical dataset |
| §4.1 | Layers renamed (quantitative computation, portfolio decision, explanation); REST API → application service; JSON → structured result |
| §4.2 | NumPy/pandas removed; SLSQP "as implemented in SciPy" kept (solver matters for App. B) |
| §4.3 | "Fifty portfolios are too many to compare" rewritten |
| §4.4 | LangGraph StateGraphs → structured multi-stage processes; model, Groq and Responses API removed (model named once in §5.2); "Python-written" → "deterministically generated"; "never sees a blank page" rewritten; ChatGroq/LangChain and Alpaca → predefined response schema / external news service; `\code{}` literals removed |
| §5 | Bootstrap block length stated; review run "through the application service"; compact configuration statement names gpt-oss-20b and gpt-oss-120b, temperature 0, run dates, and limits results to these models; software versions and commit hash moved out |
| §6 | All twelve rhetorical questions replaced by declarative topic sentences; "Python" and "JSON" wording removed; Table 4 rows "gpt-oss-120b, …" → "Model mode, …", "AI off" → "without model", case ID h02 and README reference removed from footnotes; Table 6 API routes → "Service requests"; §6.2 solver paragraph shortened (detail in App. B); §6.6 repeated stress-test figures replaced by a cross-reference |
| §7 | LangGraph removed |
| AI declaration | Standalone "Declaration on the use of AI tools" removed. Disclosure is mandatory at IEEE (Acknowledgements), Springer Nature (Methods or suitable section) and Elsevier (declaration before References) when generative AI drafts text, so one accurate sentence is kept under **Acknowledgements**; the software-development mention was dropped. A source comment explains how to move it for each publisher |
| App. A | Heading in title case; Harvey–Leybourne–Newbold, Ledoit–Wolf (2011) and Holm now cited for the tests already described |
| App. B | Renamed "Experimental Reproducibility and Robustness" and rewritten as five paragraphs: fixed data and configuration (dataset hash, shared settings, fixed seeds), deterministic validation, environment and model configuration (versions, models, provider, temperature, reasoning effort), solver-convergence sensitivity with Table 8, limitations. All paths, scripts and commands moved to the new `REPRODUCIBILITY.md` |
| Layout | Floats no longer forced out at every section (`placeins` barrier kept only before Acknowledgements and Appendix B); float fractions relaxed, which removed three half-empty pages (31 → 30 pages) |
| Bibliography | 23 uncited entries removed; 57 entries, all cited |
| Figures | Figs 1–2 labels "frozen snapshot" / "Snapshot" → "fixed dataset" / "Dataset" for consistent terminology; regenerated, otherwise unchanged |
| Scripts | `count_words.py` end marker updated to the Acknowledgements heading |

Main text is now ~8,800 words by `count_words.py` (was ~7,900): captions are excluded from the count, so moving their content into paragraphs raised it although the manuscript as a whole did not grow materially.

---

# Changelog: revision of 11 December 2026

Changes to `paper/draft/` relative to the draft of 7 December 2026. Experimental values are unchanged: the 60 figures checked by `experiments/verify_claims.py` still match their artifacts, and every data figure script asserts against the stored results before drawing. Section, figure, table and equation numbers below are those of the revised PDF.

## 1. Figures redesigned

All figures are now drawn at their printed size and included at natural size (no scaling), so the 9–10 pt text in them is the printed size. They use the Okabe–Ito colourblind-safe palette, checked with the palette validator. Each series also has a redundant line style, marker or hatch so the figures work in grayscale. Diagram labels are short technical terms and notation; explanations moved into captions and the text. Vector PDF is used for every figure.

| New | Was | Change |
| --- | --- | --- |
| Fig. 1 Concept | Fig. 1 | Six-stage flow: historical data → optimisation → selection and allocation → grounded explanation → verification → decision support. One notation line per stage, a rejection path, and a legend for the four box types (deterministic, language model, verification, output) |
| Fig. 2 Architecture | Fig. 2 | Redrawn as a computation pipeline (snapshot → estimation → optimisation → selection → verified result; facts → LLM → validator → renderer → output) with the read-only boundary and the fallback path. Implementation detail (file names, route counts, test counts, research folders) removed |
| Fig. 3 Covariance heatmap | new | See section 4 below |
| Fig. 4 Frontier | Fig. 3 | Two panels stacked vertically at full width. Larger markers and labels, label collisions removed, hatched composition bands with direct labels, legend moved below the plot |
| Fig. 5 Explanation workflows | Fig. 4 | Short block labels. Each outcome sits under the step that produces it. The number condition is now Eq. (12) and the caption |
| Fig. 6 Walk-forward | Fig. 5(a,b) | Split from the bootstrap panel. Wealth and drawdown stacked; markers and line styles per strategy; legend moved outside so it no longer hides the high profile's −31% trough |
| Fig. 7 Bootstrap | Fig. 5(c) | Separate figure, vertical boxes per ticker, solid versus hatched for GMV versus maximum Sharpe |
| Fig. 8 (Appendix A) | Fig. 7 / A1 | Two full-width panels stacked; labels with white backgrounds and leader lines; log-axis tick labels fixed |

Scripts: `experiments/figstyle.py` (new shared style), `experiments/make_figures.py` (rewritten), `experiments/make_covariance_heatmap.py` (new).

**Design conventions.** These follow common practice in published work in the bibliography: compact pipeline diagrams with notation in the blocks (Lewis et al. 2020; Yao et al. 2023), role and stage diagrams in LLM-agent papers (FinMem, TradingAgents, FinGPT), and plain risk–return plots and tables in the portfolio literature (DeMiguel et al. 2009; Ledoit and Wolf 2004; Jagannathan and Ma 2003; Gu et al. 2020). These conventions come from familiarity with those papers; no additional papers were downloaded or re-read for the figure redesign in this session.

## 2. Interface screenshots removed

- The former Fig. 6 (five dashboard screenshots) and all references to it were deleted. The screenshot files were removed from `figures/`, and `experiments/capture_review.cjs` was deleted.
- Section 4.1 now has one sentence on the web interface.
- Section 6.4 was rewritten around the decision package and its numerical consistency. It adds Table 5, an end-to-end allocation request with exact targets, display amounts and adjustments, generated by `make_tables.py` with asserts, plus a textual example of a Python-computed profile comparison. Page-by-page interface descriptions were removed.

## 3. Comparative analysis

- **Related Work (Section 2).** New paragraph on commercial platforms: Portfolio Visualizer, IBM's portfolio optimisation service, Bloomberg PORT AI commentary, BlackRock Aladdin Wealth Auto Commentary, and Morningstar's AI assistant. The LLM-agent paragraph is kept.
- **Section 6.6 "Comparative Analysis with Existing Financial Decision Support Frameworks" (new)** with **Table 7**, a capability comparison of six systems against FinanceAI on 11 parameters. It is explicitly a capability comparison, not a performance benchmark, because no comparable published results exist. "N/D" means not documented, not absent. The section states FinanceAI's limits relative to the platforms and does not claim better returns.
- No IBM product named "FinanceAI" or "Finance AI" was found. Other uses of the name are recorded in `evidence_notes.md`, section 7.
- Six new references: Portfolio Visualizer (two pages), IBM, Bloomberg, BlackRock, Morningstar. There are now 53 distinct cited works.

## 4. Covariance heatmap (Fig. 3, Section 4.2)

- **No covariance heatmap existed in the repository.** The only heatmap is a *correlation* heatmap in the dashboard (`gui/components/charts/correlation-heatmap.tsx`). The new figure is generated from the optimiser's actual input, `run_mpt_analysis().annual_covariance`: sample covariance with N−1 denominator, times 252, tickers in dataset order. Values are shown ×10², on a diverging scale symmetric about zero, with variances framed. The matrix is also written to `results/covariance_matrix.csv`.
- Section 4.2 now explains what the matrix represents and its role in GMV, maximum Sharpe and frontier construction. It reports observed features: NVDA variance 27.27×10⁻² against JNJ 2.80×10⁻²; the technology block from 4.54 to 11.30×10⁻²; the only negative entry, NVDA–JNJ at −0.86×10⁻²; Exxon Mobil's low covariances with technology stocks.
- Section 6.1 uses these findings to explain the GMV and maximum Sharpe weights.

## 5. Equations

- Every displayed equation now has a definitions paragraph directly beneath it, covering symbols, units, scaling and purpose.
- New displayed equations, with definitions, for formulas that were previously only in prose:
  - Frontier targets (Eq. 7)
  - Largest-remainder rounding (Eq. 11)
  - The number check (Eq. 12)
  - Realised return, volatility, Sharpe ratio and maximum drawdown (Eq. 13)
  - Turnover, costs and effective number of holdings (Eq. 14)
  - Bootstrap L1 distance (Eq. 15)
  - Ledoit–Wolf and EWMA estimators (Eqs. 16–17)
  - QLIKE (Eq. 18)
  - Out-of-sample R² and rank IC (Eq. 19)
- Existing equations keep their form; the profile rules are now numbered as Eqs. (8)–(9).
- **Discrepancy flagged and corrected.** The rounding quota now uses Aᵢ⁺ = max(Aᵢ, 0), as the code does. This is a precision fix only; see `evidence_notes.md`, section 8.

## 6. Other

- The abstract, the fourth contribution and the conclusion mention the capability comparison. The conclusion lists the comparison's dependence on public documentation as a limitation.
- `xurl` added so long reference URLs break; there are no overfull boxes or unresolved references.
- **Length.** The main text is about 7,900 words (`count_words.py`), up from about 6,400 and above the 7,500 target in the writing notes. The increase comes from the requested variable definitions (about 600 words) and the comparative section (about 420 words plus Table 7). The PDF is 30 pages (was 23), mainly because figures are now printed at full width.
- All negative findings are retained: no optimised portfolio beat equal weighting, forecasts did not improve portfolios, the review passed 19 of 30 held-out cases, and numerical grounding does not guarantee semantic correctness.

## Still to do before submission

These are unchanged from `evidence_notes.md`, section 5, plus three new items:

- Confirm the Bloomberg and IBM entries against their original pages, which could not be fetched directly.
- Decide whether to trim the main text back under 7,500 words if the venue enforces it.
- Consider the "FinanceAI" name overlap.
