# Changelog: revision 6, figure and table references (12 December 2026)

No scientific result or wording of a finding changed. `verify_claims.py` still
finds all 59 checked figures.

**Build status**

- 42 pages (was 41).
- 0 LaTeX errors, 0 overfull boxes, 0 undefined references, 0 BibTeX warnings,
  0 duplicate hyperlink anchors.
- The ZIP was compiled in an empty directory with BibTeX; the output text
  matches the delivered PDF.
- All 42 pages were inspected.

| Area | Change |
| --- | --- |
| Float positions | Each figure and table now stands directly above a paragraph that refers to it with `\ref{label}` (Fig.~\ref, Figure~\ref, Table~\ref). Floats were moved in `main.tex` from after their discussion to before it. |
| Placement | Figures use `[H]` from the standard `float` package, loaded with `\RequirePackage{float}` before `\documentclass` because the class loads `hyperref`. Tables use `[!htbp]`; the class's `threeparttable` tables do not accept `[H]`. Figs 4 and 8 (`[p]`) and Tables 3 and 7 (`sidewaystable`) fill whole pages, so their citing paragraph is on the page before. |
| Text | Three small edits so that the paragraph under a float cites it: §4.2 now opens with "Figure 3 shows…"; the next paragraph reads "The matrix in Fig. 3 has a clear structure"; §6.4's first paragraph cites Table 5 at "an exact allocation with a reconciled display". In §6.2 the paragraph "Alternative input estimators…", which continues the Table 3 discussion, now comes before Fig. 6. |
| Layout | Appendix A on p. 32, Appendix B on p. 36, References on p. 38. |

# Changelog: revision 5, author-requested changes (11 December 2026)

No scientific result changed. `verify_claims.py`, run against the new
`main.tex`, still finds all 59 checked figures.

**Build status**

- 41 pages.
- 0 LaTeX errors, 0 overfull boxes, 0 undefined references, 0 BibTeX warnings.
- 56 references cited, 56 rendered.
- The ZIP was compiled in two empty directories (with BibTeX, and from the
  shipped `main.bbl`); both outputs match the delivered PDF.
- All 41 pages were inspected.

| Area | Change |
| --- | --- |
| JEL codes | Kept. The journal's guidelines require them ("An appropriate number of JEL codes should be provided"). |
| Captions | Every figure caption is now a single title. Symbol, marker, band and abbreviation definitions moved into the paragraph that discusses each figure (§1, §4.1, §4.2, §4.4, §6.2, Appendix A.3). All table notes were removed; their content moved into the text, and Table 2 spells out "historical" and "point". GICS is now defined at first use. |
| AI disclosure | §5.3 "Use of Generative AI in Preparing the Manuscript" was removed at the authors' request. The journal's guidelines require documenting LLM use beyond copy-editing; see the compliance report. |
| References | Numbered style `sn-mathphys-num` (the template's default), numbered in order of first citation: `\citep` → [n], `\citet` → Author [n]. `references.bib` was converted: bare URLs, arXiv DOIs in the `doi` field, `urldate` for access dates, single-braced proceedings titles. `sn-apacite.bst` was replaced in the ZIP by the unmodified `sn-mathphys-num.bst`. |
| Layout | `\floatpagefraction` lowered to 0.6 in `main.tex`, so Figs 4 and 8 stay near their first citation with short captions. Appendix A on p. 31, Appendix B on p. 35, References on p. 37. |

# Changelog: revision 4, Digital Finance template edition (11 December 2026)

This revision moves the manuscript from `paper/draft` into the Springer Nature
journal template, December 2024 package. Figures and captions were redrawn,
and the result was checked against the Digital Finance submission guidelines.
No scientific result changed.

The negative finding stays: no optimised portfolio beat equal weighting on a
risk-adjusted basis out of sample. `verify_claims.py`, run against the new
`main.tex`, still finds all 59 checked figures.

**Build status**

- 42 pages.
- 0 LaTeX errors, 0 overfull boxes, 0 undefined references or citations.
- 56 of 56 references cited and rendered, in alphabetical order.
- All fonts embedded.
- The ZIP was extracted into empty directories and compiled there twice: once
  with BibTeX, once from the shipped `main.bbl`. Both outputs match the
  delivered PDF text page for page.
- All 42 pages were rendered and inspected.

## Changes

| Area | Change |
| --- | --- |
| Template | `\documentclass[pdflatex,sn-apa]{sn-jnl}`. `sn-jnl.cls` v3.1 and `sn-apacite.bst` are copied unmodified. Added only `array` and `tabularx`. |
| Front matter | Short title added. Author, affiliation and e-mail are bracketed placeholders, and no date is printed. The abstract (204 words) was rewritten without undefined abbreviations. 6 keywords. JEL codes G11, C61, C58 and C45 via `\pacs[JEL Classification]`. |
| Citations and bibliography | APA author–year (`\citet` and `\citep`). `references.bib` was converted for `sn-apacite.bst`. arXiv entries are `@misc`, linked by their DataCite DOI. URLs are wrapped in `\url{}`. Web sources carry a retrieval date. Proceedings names are brace-protected. "Retrieved from" is suppressed before bare DOI links. |
| Structure | `\paragraph` headings became 4.4.1 and 4.4.2, so there are at most three heading levels. Appendices A and B sit before the references, each starts on a new page, and the references start on a new page. Figure, table and equation numbering continues through the appendices, as the journal requires. |
| AI disclosure | New §5.3, "Use of Generative AI in Preparing the Manuscript", inside Experimental Setup (the journal asks for the Methods section). It names Claude (Anthropic) and what it was used for, and separates it from the gpt-oss models under study. A bracketed author-accountability sentence awaits confirmation. |
| Declarations | Supplementary information (Online Resource 1, to be supplied as `ESM_1.pdf`). Statements and Declarations covers Funding, Competing interests, Ethics, Consent, Data, Materials and Code availability, and Author contributions. Facts are stated where known; everything else is a bracketed placeholder. |
| Tables | Captions above the tables, `\botrule`, and notes via `\footnotetext`. Table 4 notes use superscript a/b. Table 2 has a two-line header. Tables 3 and 7 are `sidewaystable`. The out-of-sample equation is split with `gathered` to remove an overfull line. |
| Captions | Every caption is a short title with no final punctuation, then a *Notation:* note that defines every symbol and abbreviation in the figure. Fig. 2 states that num(a) ⊆ num(ℱ_I) is not semantic correctness. Fig. 3 states units of 10⁻², not a correlation, and near-zero is not independence. Fig. 7 states the 1.5 IQR whisker convention. Colour words were removed from captions ("grey lines", "Colour bar"), because print is black and white. |
| Figures (all) | Redrawn by `figure_sources/make_df_figures.py` with `dfstyle.py`. Width 129.5 mm; Arial 8–8.5 pt; Okabe–Ito colours; lines at least 0.3 pt; no transparency. Saved as `Fig1`–`Fig8`: `.pdf` (Type 42, embedded), `.eps` (Type 3, embedded) and `.png` preview. Grayscale-readable through fill lightness, edge style, hatching and marker shape. |
| Figs 1, 2, 5 | Shared four-category legend: deterministic computation, language model, verification and output. A lower band marks a stage's secondary category. |
| Fig. 2 | Redesigned. A dataset box with the actual rebased price series (10 stocks × 1,255 days, asserted in code). A result box with the actual frontier, GMV and maximum Sharpe markers, and the medium-profile weights. A document-style output with the actual 10,000 USD allocation, μ_p 34.49% and σ_p 20.11%. Read-only boundary, validator condition and fallback path. No screenshots and no invented values. |
| Figs 3, 4, 6, 7, 8 | Legends and colour bar moved above the plots; panel labels (a) and (b); no titles. Fig. 3 picks text colour by contrast (at least 5.1:1) and uses Unicode minus signs. Fig. 6 has explicit date ticks. Fig. 8 label collisions were removed. |
| EPS export | Ghostscript dropped the Arial Type 42 text in the EPS files. `dfstyle.save()` now writes the EPS with `ps.fonttype` 3. All eight EPS files were rendered with Ghostscript to confirm the text is present. |
| Packaging | `build.sh` (pdflatex, bibtex, pdflatex ×2, plus an error summary). `README_submission.txt` ships in the ZIP as `README.txt`. `\graphicspath{{./}{figures/}}`, so the flat ZIP and the repository layout both compile. |

## New files (outside the ZIP unless noted)

- `paper/digital_finance/main.tex`, `references.bib`, `sn-jnl.cls`,
  `sn-apacite.bst`, `build.sh` (all except `build.sh` are in the ZIP)
- `paper/digital_finance/figure_sources/dfstyle.py`, `make_df_figures.py`
- `paper/digital_finance/figures/Fig1`–`Fig8` (`.pdf` and `.eps` are in the ZIP)
- `paper/digital_finance/FinanceAI_Digital_Finance_Final.pdf`
- `paper/digital_finance/FinanceAI_Digital_Finance_LaTeX_Submission.zip`
- `paper/digital_finance/DIGITAL_FINANCE_COMPLIANCE.md`
- this changelog

To regenerate the figures and the PDF from the repository root:

```bash
python paper/digital_finance/figure_sources/make_df_figures.py
cd paper/digital_finance && bash build.sh [path/to/TeX/bin]
```

## Known caveats

- Spacing in the JEL line ("G11 , C61") and the trailing ";" after the e-mail
  come from the unmodified class.
- The extra space after DOI-only reference entries comes from the unmodified
  bst.
- SciPy and NumPy references end in "et al." (`and others`). APA 7 encourages
  up to 20 authors.
- Figures fit the template's text block. The journal's print format (119 or
  174 mm) is unconfirmed; see the compliance report.
- Tested with TeX Live (TinyTeX) pdfLaTeX only. Not tested on Overleaf or
  MiKTeX.
