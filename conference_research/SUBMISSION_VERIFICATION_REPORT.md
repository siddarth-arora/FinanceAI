# Submission verification report

Paper: *True in Sample, Fragile out of Sample: Calibrated Resampling Support for
Claims in Portfolio Explanations* (Springer LNCS format).

Deliverables:

- `Springer_Conference_Paper.pdf`: the compiled paper, 12 pages including references.
- `Springer_Conference_Paper_Overleaf.zip`: the complete LaTeX project, including the class, bibliography style, figures and tables.
- `conference_abstract.txt`: the abstract as plain text.

This report is separate from the paper and is not part of the submission.

## 1. Summary

| Check | Result |
| --- | --- |
| Template | Official Springer *Proceedings LaTeX2e package*, `llncs.cls` v2.25 (2026/09/03), `splncs04.bst`, both unmodified |
| Length | 12 pages including references (limit: 12) |
| Abstract | 246 words (template: 150–250); 6 keywords |
| Compilation | No errors, no overfull boxes, no undefined references or citations, no BibTeX warnings; one mild underfull line (badness 1371) in reference 10, caused by a long URL |
| Citations | 25 cited, 25 in the bibliography, one-to-one; 21 DOIs re-checked against Crossref today, 3 proceedings papers against the publisher page |
| Numbers | Every number in the text traced to `experiments/robust_claims/results/summary.json` or recomputed from the raw results |
| Tests | `pytest`: 575 passed, 1 skipped; `python -m src.main` runs; `git diff --check` clean |
| ZIP | Extraction is byte-identical to `conference_research/springer_paper/` and compiles to the same PDF |

## 2. Formatting compliance (against the supplied template)

| Item | Template (`samplepaper.tex`, v2.25) | Before | Now |
| --- | --- | --- | --- |
| Class file | v2.25 (2026/09/03), with `\Description` alt-text support | v2.26 (2025/02/25), from CTAN | Supplied v2.25 file, unmodified |
| Fonts | `fontenc` T1, `newtxtext`, `newtxmath[varvw]` (Times) | T1 only (Computer Modern) | As template; `amssymb` removed because it clashes with `newtxmath` |
| Hyperlinks | URLs in blue roman (`\UrlFont`, `\urlstyle{rm}`) | All links coloured dark blue | Links not coloured (`hidelinks`); URLs blue roman, as template |
| Title, running heads | `\titlerunning`, `\authorrunning` "F. Author et al." | Present | Unchanged; "S. Arora et al." |
| Authors, affiliation, e-mail | `\author`, `\institute`, `\email`, optional `\orcidID` | No ORCID iDs | No ORCID iDs added (none provided; see §8) |
| Abstract and keywords | 150–250 words; `\keywords{... \and ...}` ending with a period | 237 words; no final period | 246 words; final period added |
| Heading levels | Two numbered levels; third level is a bold run-in `\subsubsection` | Run-in headings used `\paragraph` (the fourth, italic level) | All run-in headings are `\subsubsection`, in title case |
| Table captions | Above the table | Above | Above, shortened |
| Figure captions | Below the figure | Below | Below, shortened |
| Figure alt text | `\Description{...}` in each figure environment | None | Added to all three figures; written to `DescriptionTexts.txt` at compile time |
| Equations | Displayed and numbered | One numbered, one unnumbered | Both numbered and referenced: (1) portfolios, (2) support |
| Citations | Numeric, square brackets, `splncs04` | `splncs04` | Unchanged; proceedings entries now include a publisher |
| Acknowledgements, disclosure of interests | `credits` environment, `\ackname`, `\discintname` | A non-standard "Disclosure" paragraph about prior work | Paragraph removed; the journal manuscript is no longer cited (authors' request); `credits` not used because no statements were provided (see §8) |
| Margins, spacing, page size | Set by the class | Not changed | Not changed |

## 3. Figures

All three figures were redrawn. They had been drawn 7 in wide and scaled to the
LNCS text width of 122 mm (4.8 in), so their 7–8 pt labels printed at about
5 pt. They are now drawn at 122 mm, so the 6–7 pt labels print at that size.
All are vector PDFs with embedded TrueType fonts.

Colour means the same thing in every figure:

- Blue: recalibrated support.
- Orange: raw support.
- Aqua: half-split check.
- Yellow: group base rate.
- Black: observed validity, or the truth-only verifier.

Each series also has its own marker and line style, so the figures remain
readable in grayscale. The palette is the validated categorical set used before.

| Figure | Change |
| --- | --- |
| Fig. 1, framework | Rebuilt as two rows of five boxes, each holding a small glyph instead of text: return paths for the window; a frontier with GMV, MS and EW; claim chips; resampled block strips with a grid of true and false draws; an isotonic step map with a threshold; a speech bubble for the model; and filled, half-filled and crossed markers for stated, qualified and rejected claims. All connectors are straight vertical or horizontal arrows; the previous diagonal arrow crossing the layout is gone. The glyphs are schematic, which both the caption and the generating script state. |
| Fig. 2, reliability | Redrawn at print width with a shared x label and a legend in one row. The data and binning (ten equal-width bins with at least 30 claims) are unchanged. |
| Fig. 3, selective statement and stability | Panel (b) previously overlaid six lines. It is now three small panels, (b)–(d), one per family. Raw support is orange and dashed, observed validity is black and solid, the gap between them is shaded, and the calibration period has a grey background. Panel (a) marks the calibrated operating point (44.2% coverage, 88.8% validity). One shared legend sits below the panels. |

Generation: `python -m experiments.robust_claims.diagram` and
`python -m experiments.robust_claims.figures`. The second command is a new
figures-only entry point that leaves `summary.json` untouched. Every rendered
figure was inspected at 4× zoom; there are no overlapping or cropped labels.

## 4. Captions and cross-references

- **Shorter captions.** Every caption is now one or two short sentences. The
  material removed from them now appears in the text:
  - column keys for Tables 1–4;
  - the definition of ΔBrier and the Diebold–Mariano exception for the L = 63 variant;
  - the meaning of a dash in Table 3;
  - the recalibration of each robustness setting on its own pre-2000 claims;
  - the reliability binning and the meaning of the cross;
  - the meaning of the circle in Fig. 3(a).
- **Referenced in the text.** Every figure, table and numbered equation is
  referenced with `\ref` (labels `fig:*`, `tab:*`, `eq:*`), in mid-paragraph
  rather than as a paragraph's opening words. The previous opening "Figure 1
  summarises the framework" was rewritten.
- **First mention before placement.** Table 1 is first cited in Sect. 3.2, before
  it appears. The other floats are cited in the paragraph they accompany.
- **Notation.** The text uses "Fig." and "Table" throughout, as the class does in captions.

## 5. Writing

The text was revised line by line. The main changes:

- **Abstract.** The 68.5% figure now says it covers claims made from 2000
  onwards (see §6). The closing clause "a limit that resampling cannot
  overcome" was removed as stronger than the evidence. "Allocation and risk
  claims" became "allocation claims and pairwise risk comparisons", because
  portfolio-level risk claims never reached the threshold.
- **Journal manuscript no longer cited.** At the authors' request, every
  citation of their journal manuscript under review (`arora2026`) was removed,
  with its bibliography entry. The paper now describes the reused engine as "an
  earlier decision-support system of ours". Three results that came only from
  the manuscript were deleted, not left without a source: the Sharpe example
  (1.52 vs 1.05 in sample, 1.92 vs 1.43 walk-forward), the PG/JNJ failure case
  and the statement about its bootstrap diagnostic. L2 is now illustrated by a
  generic example: naming the wrong asset as the largest holding.
- **Results.** Each paragraph now explains the columns of the table it uses.
  "Stable for 54 years" became "persisted in every year of the 54-year sample"
  for return claims. The yearly gap stays above 0.12 in every year, but it
  varies, so "stable" overstated it.
- **Tense.** Method sections use the present tense; observed results use the past.
- **Terminology.** Terms now match across the text and tables:
  - SB (stationary bootstrap);
  - iso. (isotonic recalibration);
  - ECE, AUROC and AURC, spelled out at first use;
  - "truth only", "group base rate", "stated" and "qualified".

## 6. Technical and numerical verification

**Implementation checks against the method text.** These were checked in the
code:

| Paper statement | Code |
| --- | --- |
| 252 × arithmetic mean; covariance with denominator W − 1, × 252 | `robust_claims/analysis.py:85` |
| Holding threshold 1%, concentration 40% | `agent/profiles.py:22-23`, imported unchanged |
| Stationary, i.i.d., Gaussian and half-split schemes | `robust_claims/resampling.py` |
| Persistence and realisation targets | `robust_claims/outcomes.py` |
| ECE over ten equal-width bins; Newey–West lag | `robust_claims/calibration.py` |
| Qualifier sentence | Quoted verbatim from `robust_claims/verifier.py:86` |
| 18 unit tests | `tests/robust_claims/test_robust_claims.py` |
| Only the L = 63 variant has p ≥ 0.05 against the proposed scorer | Printed by `make_tables` |

**Numbers.** Every number in the revised text was compared with the previous,
already reconciled version. The numbers that are new are:

- p < 0.05, moved from the Table 2 caption into the text;
- 0.84, 0.82, 0.49, about 0.3 and 89%, used in the alt text.

The alt-text values were recomputed from `results/ff10_main`:

- family validity rates in the test period: 0.841 (allocation), 0.820 (risk) and 0.486 (return);
- mean yearly gap between support and validity: 0.01 (allocation), 0.11 (risk) and 0.29 (return).

**Corrections made:**

1. **Abstract.** The text said 68.5% of claims from the whole 1971–2025 study held six months later. 68.5% is the rate for the 40,170 test claims made from 2000 onwards; across all 84,056 claims it is 69.5%. The abstract, the plain-text abstract and `JOURNAL_VS_CONFERENCE_DIFFERENTIATION.md` were corrected.
2. **FinDVer.** The text said FinDVer verifies claims "over financial tables". Its title says long, hybrid-content financial documents; the text now says long financial reports that combine text and tables.
3. **Fig. 3 description.** "Stable for 54 years" was qualified as described in §5.

## 7. Reference verification

- **DOIs against Crossref.** All 21 DOI-bearing entries were re-queried today.
  Title, author surnames in order, year, volume and pages all match. The only
  exception is newey1987: Crossref records only the first page (703); the
  published range 703–708 is kept.
- **Entries without a DOI** were checked on the official proceedings pages:
  - guo2017: PMLR, vol. 70, pp. 1321–1330.
  - mohri2024: PMLR, vol. 235, pp. 36029–36047. The page range was missing and has been added.
  - geifman2017: NeurIPS 2017. The arXiv eprint field, which `splncs04` does not print, was replaced by the official NeurIPS proceedings URL.
- **Publisher fields added** (needed by `splncs04` to print a proceedings entry fully):
  - ACM: zadrozny2002, kim2024.
  - PMLR: guo2017, mohri2024.
  - Association for Computational Linguistics: min2023, manakul2023, zhao2024findver.
  - Curran Associates: geifman2017.
- **Entries outside a publisher database:**
  - frenchlibrary: the data library page, with its vintage and retrieval date.
- **Coverage.** Every `\cite` key has an entry and every entry is cited.
- **Support for claims.** The table matching each claim to its source in
  `REFERENCE_VERIFICATION_REPORT.md` still holds. The one wording change was the
  FinDVer description (§6).

## 8. Requires author action

None of the following items was invented. Each needs a decision or information
that only the authors have.

1. **Disclosure of interests (required by the template).** The v2.25 sample paper states that competing interests must be declared, or their absence stated, in a `credits` environment at the end of the paper (or in EquinOCS if the venue uses it). No statement was provided, so none was written. To add one, place it before the bibliography:
   ```latex
   \begin{credits}
   \subsubsection{\ackname} ...            % optional: funding, thanks
   \subsubsection{\discintname} ...        % required
   \end{credits}
   ```
   This adds about four lines; page 12 has room.
2. **AI-assistance statement.** Springer's policy asks that use of AI tools beyond copy editing be documented in the Methods section. The Implementation paragraph now states: "The analysis code and the text of this paper were drafted with the assistance of an AI coding assistant (Claude Code, Anthropic)." This is accurate for the work done in this repository. Edit the wording to match each author's actual contribution and the venue's policy; do not remove it while it remains true.
3. **ORCID iDs.** The template shows `\orcidID{...}` after each author. Add them if the authors have them.
4. **Authorship.** The author list, order, affiliation, e-mail addresses and corresponding author are copied from the journal manuscript. Confirm all of them for this paper.
5. **Concurrent-submission disclosure.** The journal manuscript is no longer cited, at the authors' request. The paper still says that it builds on an earlier system of the authors and reuses its engine unchanged. Many conferences and journals require concurrent or overlapping submissions to be declared in the submission form or to the editors, whether or not the paper cites them. Check both the conference and the journal policies. If the journal paper is published first, consider citing it in the camera-ready version.
6. **Anonymisation.** If the venue is double-blind, remove the author block and e-mails, and change "an earlier decision-support system of ours" to neutral wording.
7. **Venue-specific rules.** No conference was named. Check its page limit (12 pages including references was assumed), its alt-text requirements (`DescriptionTexts.txt` is generated on compile) and any required statements, such as data or code availability.
8. **Overleaf check.** The paper was compiled with Tectonic 0.17.0 (XeTeX). On Overleaf with pdfLaTeX, line breaks can differ slightly. Compile once and confirm it is still 12 pages.

## 9. Known limitations (unchanged, stated in the paper)

- The live study of language-model explanations was not run, because the provider rejected the API key (HTTP 401). The paper reports no results on generated text beyond the journal's failure case.
- Run-in headings use the class's standard vertical spacing, and a few pages end slightly short (at most about four lines) because headings are kept with their first lines. Both are class behaviour and were left as they are.

## 10. Files changed

- **Paper:**
  - `springer_paper/main.tex`
  - `springer_paper/llncs.cls` (replaced by the supplied v2.25)
  - `springer_paper/references.bib`
  - `springer_paper/sections/*.tex`
  - `springer_paper/tables/*.tex` (regenerated)
  - `springer_paper/figures/*.pdf` (regenerated)
  - `springer_paper/README.md`
- **Code:**
  - `experiments/robust_claims/figures.py`: print-width figures and a figures-only entry point.
  - `experiments/robust_claims/diagram.py`: the new framework diagram.
  - `experiments/robust_claims/make_tables.py`: shorter captions, column units and spacing.
- **Deliverables:**
  - `Springer_Conference_Paper.pdf`
  - `Springer_Conference_Paper_Overleaf.zip`
  - `conference_abstract.txt`
  - `JOURNAL_VS_CONFERENCE_DIFFERENTIATION.md` (the 68.5% scope)
