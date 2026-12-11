# Digital Finance compliance report: FinanceAI manuscript

Status as of 11 December 2026, for
`FinanceAI_Digital_Finance_Final.pdf` (42 pages) and
`FinanceAI_Digital_Finance_LaTeX_Submission.zip` (22 files).

## Sources

- **[G]** Digital Finance submission guidelines,
  <https://link.springer.com/journal/42521/submission-guidelines>, retrieved
  11 December 2026. This is the only journal-specific source used.
- **[T]** Springer Nature LaTeX template package, December 2024 version:
  `sn-article.tex`, `sn-jnl.cls` v3.1 and `sn-mathphys-num.bst`.
- **[U]** The authors' revision 4 and 5 specifications. These are internal
  requirements, not an official source.

Status **Deviation** marks an author decision that departs from [G].

Status values:

- **Done**: implemented and checked.
- **Partial**: implemented with a placeholder or a known caveat.
- **Open**: not possible without author input.

## 1. Source package and template

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Submit LaTeX source with all style files and figures, plus a PDF of the compiled output | [G] | The ZIP holds `main.tex`, `sn-jnl.cls`, `sn-mathphys-num.bst`, `references.bib`, `main.bbl`, Fig1–Fig8 as `.pdf` and `.eps`, and `README.txt`. The compiled PDF is supplied separately. | Done | – | – |
| Use the Springer Nature LaTeX template | [G], [T] | `\documentclass[pdflatex,sn-mathphys-num]{sn-jnl}`, the template's default numbered style. Class and bst are byte-identical to the package (SHA-256 `36d0c3273a59…` and `b3a7c7fbcc1e…`). `\floatpagefraction` is lowered to 0.6 in `main.tex` so that full-page figures with short captions are placed near their first citation, and the standard `float` package is loaded before the class (it must precede the class's `hyperref`) for `[H]` figure placement; the class file is unchanged. | Done | – | – |
| ZIP compiles on its own | [U] | Extracted into two empty directories and compiled with TeX Live (TinyTeX), pdfLaTeX. With BibTeX (bbl deleted first): 0 errors, 0 overfull boxes, 0 undefined references. With only the shipped `main.bbl`: 0 errors, 0 undefined. Both outputs match the delivered PDF text page for page. | Done | Overleaf and MiKTeX were not tested. | – |

## 2. Title page and front matter

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Concise, informative title | [G] | Title and short title as specified. | Done | – | – |
| Author names, affiliations (institution, department, city, country), corresponding author with active e-mail, 16-digit ORCID if available | [G], [T] | `\author*`, `\affil*` and `\email` hold bracketed placeholders. Nothing was invented. | Open | Real names, affiliations, e-mail and ORCIDs. | Required |
| No draft date | [U] | No date is printed. | Done | – | – |
| Abstract of 150–250 words with no undefined abbreviations or unspecified references | [G] | 204 words. No abbreviations or citations. | Done | – | – |
| 4–6 keywords | [G] | 6 keywords. | Done | – | – |
| Appropriate JEL codes | [G] | `\pacs[JEL Classification]{G11, C61, C58, C45}`. Kept in revision 5: [G] states that "an appropriate number of JEL codes should be provided". | Done | – | Confirm the code choice |
| Acknowledgments of people and funds in a separate title-page section; funders named in full | [G] | No acknowledgments section (none supplied). Funding is a placeholder under Statements and Declarations. | Open | Add acknowledgments if any; funders in full. | Required |

## 3. Text structure and style

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Decimal headings, at most three levels | [G] | Deepest level is 4.4.1 and 4.4.2. Appendix sections go down to A.3 and B.5. | Done | – | – |
| Abbreviations defined at first mention | [G] | Defined in the text; figure and table notation notes repeat the definitions. | Done | – | – |
| Table footnotes as superscript lower-case letters | [G] | Revision 5 removed all table notes; abbreviations and qualifiers are defined in the text that discusses each table, and Table 2 spells out its labels. | Done | – | – |
| LLMs are not authors; LLM use documented in the Methods section (copy-editing only is exempt) | [G] | §5.3 "Use of Generative AI in Preparing the Manuscript" was removed at the authors' request in revision 5. The manuscript no longer discloses that a generative AI assistant drafted text and wrote figure and table scripts. The gpt-oss models remain described as components of the system under study. | Deviation | [G] requires documenting LLM use beyond copy-editing. If the authors' own use goes beyond copy-editing, a disclosure is still required by the journal. | Required: authors decide and take responsibility |
| No test counts; negative findings kept | [U] | No automated-test counts. The text keeps that no optimised portfolio beat equal weighting out of sample. | Done | – | – |

## 4. Statements and declarations

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| "Statements and Declarations" heading in the paper; incomplete declarations are returned | [G] | `\section*{Statements and Declarations}` holds Funding, Competing interests, Ethics approval and consent to participate, Consent for publication, Data availability, Materials availability, Code availability and Author contributions. | Partial | Placeholders: funding, competing interests, code availability, author contributions. | Required |
| Author contributions and competing interests entered in the submission interface (only that version is published) | [G] | Not applicable to the source files. | Open | Enter both at submission and keep them consistent with the PDF. | Required |
| Data availability statement (mandatory) | [G] | Names the source (Yahoo Finance), the period and the SHA-256 identification; the availability terms are a placeholder. | Partial | State where and under which terms data and recorded results can be obtained, given the data provider's terms. | Required |
| Ethics and consent | [G] | "Not applicable" (no human participants, personal data or animals), with a bracketed confirmation. | Partial | Remove the brackets. | Required |

## 5. References

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Cite references by name and year | [G] | Revision 5 switched to numbered citations at the authors' request: `sn-mathphys-num` (natbib `numbers,sort&compress`); `\citep` gives [n], `\citet` gives Author [n]. | Deviation | The journal's text asks for author–year. Production may restyle, or the editor may ask for author–year; switching back means changing the class option to `sn-apa` and the bib URL format. | Confirm |
| Reference list contains only cited works, alphabetized by first author | [G] | 56 entries; 56 cited, 56 rendered, none missing. Numbered in order of first citation, not alphabetized (follows from the numbered style). | Deviation | As above. | Confirm |
| DOIs as full links where available | [G] | Full `https://doi.org/` links. The 10 arXiv preprints use their DataCite DOI links. Web sources have URL and "Accessed 11 December 2026". | Done | – | – |
| List only works published or accepted | [G] | 10 arXiv preprints and 6 web documents (product pages and press releases) are listed, all publicly available and verified in revision 3. | Partial | Decide whether preprints and web sources stay in the list or move to the text. | Required |
| APA 7 author lists | [G] | Not applicable to the numbered style chosen. SciPy and NumPy entries still end in "et al." (`and others`). | Done | – | – |

## 6. Tables

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Arabic numbering, cited in order, caption for each table | [G], [T] | Captions above the tables; `\toprule`, `\midrule` and `\botrule`. Tables 3 and 7 are `sidewaystable`; Table 8 is in Appendix B and continues the numbering. | Done | – | – |
| Each table referred to in the paragraph below it (author request, revision 6) | [U] | Every table is cited with `Table~\ref{label}`. Tables 1, 2, 4, 5, 6 and 8 stand directly above a paragraph that cites them (`[!htbp]`; the class's `threeparttable` tables do not accept `[H]`). Tables 3 and 7 are full-page `sidewaystable`s, so their citing paragraph is on the preceding page. | Done | – | – |

## 7. Figures

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Vector graphics, EPS preferred; fonts embedded | [G] | Each figure is supplied as vector PDF (TrueType Arial subsets, embedded) and as EPS, with glyphs embedded as Type 3 outlines. Type 42 EPS text was dropped by Ghostscript, so EPS export was switched to Type 3. All eight EPS files were rendered with Ghostscript and the text appears. The manuscript PDF has no unembedded fonts. | Done | – | – |
| Each figure referred to in the paragraph below it (author request, revision 6) | [U] | Every figure is cited with `Fig.~\ref{label}` or `Figure~\ref{label}`. Figs 1, 2, 3, 5, 6 and 7 use `[H]` and stand directly above a paragraph that cites them. Figs 4 and 8 fill a page (`[p]`), so their citing paragraph is on the preceding page. | Done | – | – |
| File names Fig1, Fig2, … | [G] | `Fig1`–`Fig8` (`.pdf`, `.eps`, plus `.png` previews outside the ZIP). | Done | – | – |
| State the graphics program | [G] | `README.txt` names Python and matplotlib 3.11. | Done | – | – |
| Lettering in Helvetica or Arial, 8–12 pt, minimal size variance, no titles or captions inside figures | [G] | Arial at 8.0–8.5 pt at final size; panel labels (a) and (b); no figure titles. Diagram boxes carry stage names, not titles. | Done | – | – |
| Lines at least 0.3 pt; no faint lines or lettering | [G] | Thinnest line 0.3 pt (weight-bar edges, Fig. 2); grid 0.5 pt. | Done | – | – |
| Size: 119 mm wide (small journals) or 174 mm (large), height up to 195 or 234 mm | [G] | All figures are 129.5 mm wide (template text block 130.7 mm) and 66–159 mm high, included at 100%. | Partial | [G] does not say whether Digital Finance is small or large format. If small, production scaling to 119 mm (×0.92) would bring lettering to about 7.4 pt and the thinnest line to 0.28 pt. Fix by setting `TEXTWIDTH = 4.69` in `figure_sources/dfstyle.py` and regenerating. | Confirm with the editorial office |
| Parts labelled with lower-case letters | [G] | (a) and (b) in Figs 4, 5 and 8. | Done | – | – |
| Appendix figures continue the main numbering | [G] | Fig. 8, Table 8 and appendix equations continue from the main text; the template's A1 style is overridden. | Done | – | – |
| Caption: "Fig." and number in bold, no punctuation after the number or at the end, all elements identified | [G], [T] | Class format "**Fig. 3** Title". Revision 5 shortened every caption to a single title; the definitions of all symbols, markers, bands and abbreviations moved to the paragraph that discusses each figure. No caption ends in punctuation. | Partial | [G] asks that captions identify all elements; they are now identified in the text instead. | Confirm the short-caption choice |
| Print in black and white: information still visible, no colour references in captions | [G] | Categories differ in fill lightness and edge style; bars use hatching; series use marker shapes. Two caption references to colour ("grey lines", "Colour bar") were replaced. §1 still names the legend colours in running text, together with the line styles. | Done | – | – |
| Accessibility: descriptive captions, patterns in addition to colour, lettering contrast at least 4.5:1 | [G] | Okabe–Ito palette. Hatching in Figs 2, 4 and 7. Text in #111111, #404040 or #B34700 (5.5:1); heatmap annotations at least 5.1:1. | Done | – | – |
| Generative AI images policy | [G] | No figure was made with an image-generation tool. Charts plot the study's data; Fig. 2 uses the actual price series (asserted 1,255 × 10) and the actual medium-profile allocation. | Done | – | – |
| Four-category legend on Figs 1, 2 and 5; statistical figures with their own legends or colour bars above | [U] | As specified. Mixed stages are shown with a lower band of the secondary category. | Done | – | – |
| Notation for Figs 2, 3 and 7 (num(a) ⊆ num(ℱ_I) is not semantic correctness; ×10⁻², not a correlation, near-zero is not independence; whisker convention) | [U] | Now stated in the paragraphs of §4.1, §4.2 and §6.2 instead of the captions. Fig. 3's caption keeps the unit "values ×10⁻²". | Done | – | – |

## 8. Supplementary information

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Cite as "Online Resource n"; files named ESM_n; each file gives title, journal, authors, and the corresponding author's affiliation and e-mail; concise caption | [G] | Online Resource 1 is cited in the text and in the Supplementary information heading, with a bracketed instruction naming ESM_1.pdf. | Open | Prepare `ESM_1.pdf`, for example from `paper/draft/SUPPLEMENTARY_EVALUATION.md` and the reproduction instructions, with the required header information. | Required |

## 9. Layout

| Requirement | Official source | Implementation | Status | Outstanding | Author confirmation |
| --- | --- | --- | --- | --- | --- |
| Appendices before the references, each starting on a new page; references on a new page | [U], [T] | Appendix A on p. 32, Appendix B on p. 36, References on p. 38 (42 pages). No blank pages. All figures and tables appear in order, before the Conclusion (Fig. 8 and Table 8 in the appendices). | Done | – | – |
| Page-by-page layout check | [U] | All 42 pages of the revision 6 PDF were rendered and inspected. | Done | – | – |

## Not claimed

The manuscript is **not** submission-ready. The following items need author
input first:

- author details;
- funding;
- competing interests;
- the data and code availability statements;
- author contributions;
- the ethics and consent confirmations;
- the decision on disclosing AI assistance, which revision 5 removed although [G] requires it for use beyond copy-editing;
- the numbered reference style, which departs from the journal's author–year instruction;
- Online Resource 1;
- confirmation of the figure width with the editorial office.
