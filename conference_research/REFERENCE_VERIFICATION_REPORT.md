# Reference verification report

Scope: all 37 references verified for the paper. The final `springer_paper/references.bib`
holds the 26 that the final text cites (the SciPy paper was added on 24 December
2026 for the solver description); 9 verified entries were removed to meet
the 12-page limit, one because it did not support its sentence, and the authors'
own journal manuscript at their request (marked below). Checked on 22 December 2026.

## Method

1. **DOI entries (29).** Each DOI was resolved through the Crossref REST API
   (`api.crossref.org/works/<doi>`, generic client name, no personal data sent).
   Title, authors, year, venue, volume, issue and pages from Crossref were
   compared field by field with the BibTeX entry.
2. **Entries without a Crossref DOI (5).** PMLR, ICLR, NeurIPS and arXiv
   entries were checked against the publisher or arXiv landing page found by web
   search.
3. **Data source and own work (2).** The French data library entry records the
   URL, the CRSP vintage of the files used and the retrieval date. The journal
   manuscript was listed as under review, with the title and authors copied from
   the manuscript PDF; it was later removed at the authors' request.

No citation was added from memory alone. Each claim the paper attributes to a
source was checked against that source's abstract or published summary.

## Results

| Key | Identifier | Status | Notes |
| --- | --- | --- | --- |
| markowitz1952 | 10.1111/j.1540-6261.1952.tb01525.x | Verified | J. Finance 7(1):77–91 |
| michaud1989 | 10.2469/faj.v45.n1.31 | Verified | FAJ 45(1):31–42 |
| bestgrauer1991 | 10.1093/rfs/4.2.315 | Verified; **removed (page limit)** | RFS 4(2):315–342 |
| chopra1993 | 10.3905/jpm.1993.409440 | Verified | JPM 19(2):6–11 |
| broadie1993 | 10.1007/BF02282040 | Verified | Ann. Oper. Res. 45:21–58 |
| kansmith2008 | 10.1287/mnsc.1070.0852 | Verified | Manag. Sci. 54(7):1364–1380 |
| demiguel2009 | 10.1093/rfs/hhm075 | Verified | RFS 22(5):1915–1953 |
| jorion1992 | 10.2469/faj.v48.n1.68 | Verified; **removed (page limit)** | FAJ 48(1):68–74 |
| scherer2002 | 10.2469/faj.v58.n6.2489 | Verified; **removed (page limit)** | FAJ 58(6):98–109 |
| ledoitwolf2008 | 10.1016/j.jempfin.2008.03.002 | Verified; **removed (page limit)** | J. Empir. Finance 15(5):850–859 |
| efron1979 | 10.1214/aos/1176344552 | Verified | Ann. Stat. 7(1):1–26 |
| politis1994 | 10.1080/01621459.1994.10476870 | Verified | JASA 89(428):1303–1313 |
| felsenstein1985 | 10.1111/j.1558-5646.1985.tb00420.x | Verified | Evolution 39(4):783–791 |
| efron1996 | 10.1073/pnas.93.14.7085 | **Corrected** | First lookup returned 10.1073/pnas.93.23.13429, which is the later correction notice. Replaced with the original article, PNAS 93(14):7085–7090 (re-checked on Crossref). |
| brier1950 | 10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2 | Verified | Mon. Weather Rev. 78(1):1–3 |
| gneiting2007 | 10.1198/016214506000001437 | Verified | JASA 102(477):359–378 |
| zadrozny2002 | 10.1145/775047.775151 | Verified | KDD 2002, 694–699 |
| naeini2015 | 10.1609/aaai.v29i1.9602 | Verified; **removed (page limit)** | AAAI 2015 |
| guo2017 | PMLR 70 | Verified | ICML 2017, PMLR 70:1321–1330 (publisher page) |
| geifman2017 | NeurIPS proceedings URL | Verified, **pages removed** | NeurIPS 30 (2017). Page numbers could not be confirmed from an authoritative source; the entry carries the volume and the official proceedings URL (the arXiv ID 1705.08500 was dropped because `splncs04` does not print it). |
| diebold1995 | 10.1080/07350015.1995.10524599 | Verified | JBES 13(3):253–263 |
| newey1987 | 10.2307/1913610 | Verified, **pages completed** | Crossref lists only the first page (703). The range 703–708 is the published article range in Econometrica 55(3). |
| mohri2024 | PMLR 235 | Verified | ICML 2024 (publisher page) |
| rubintoles2025 | ICLR 2025 proceedings | Verified; **removed (page limit)** | Author list and title on the proceedings page |
| ji2023 | 10.1145/3571730 | Verified | ACM Comput. Surv. 55(12) |
| zhao2024findver | 10.18653/v1/2024.emnlp-main.818 | Verified | All authors checked |
| min2023 | 10.18653/v1/2023.emnlp-main.741 | Verified | EMNLP 2023 |
| manakul2023 | 10.18653/v1/2023.emnlp-main.557 | Verified | EMNLP 2023 |
| farquhar2024 | 10.1038/s41586-024-07421-0 | Verified; **removed (page limit)** | Nature 630:625–630 |
| famafrench1997 | 10.1016/S0304-405X(96)00896-3 | Verified | JFE 43(2):153–193 |
| zhou2023 | 10.18653/v1/2023.emnlp-main.335 | Verified; **removed (misattributed)** | EMNLP 2023. It studies how uncertainty wording in prompts affects model behaviour, not reader reliance, so it did not support the sentence it was cited for; replaced by kim2024. |
| kim2024 | 10.1145/3630106.3658941 | Verified | FAccT 2024; user study of how LLM uncertainty expressions affect reliance and trust. Cited for the reader-reliance sentence in Related Work. |
| romanko2023 | 10.1007/s43069-023-00277-6 | Verified; **removed (page limit)** | Oper. Res. Forum 4, article 91 |
| kang2023 | arXiv:2311.15548 | Verified; **removed (page limit)** | Cited as an arXiv preprint |
| virtanen2020scipy | 10.1038/s41592-019-0686-2 | Verified (added 24 Dec 2026) | Nature Methods 17(3):261–272; first three authors as on Crossref, then "others". Cited for SLSQP in SciPy. |
| frenchlibrary | URL | Verified | Data source; CRSP vintage 202610, retrieved 22 Dec 2026 |
| arora2026 | none | Unpublished; **removed (authors' request)** | Authors' own journal manuscript, under review. Removed with every claim that depended on it. |

Two verified entries were removed because the final text does not cite them:
Weber et al. 2024 (XAI in finance review, 10.1007/s11301-023-00320-0) and the
gpt-oss model card (arXiv:2508.10925).

## Residual risks

- The NeurIPS page range for `geifman2017` is omitted; add it if the venue
  requires page numbers.
- `arora2026` is no longer cited. Disclose the concurrent journal submission
  where the venue requires it; see `SUBMISSION_VERIFICATION_REPORT.md` §8.
- BibTeX with `splncs04.bst` was run (Tectonic 0.17.0) and the rendered list
  was inspected page by page. The CRSP acronym was braced to keep its case.

## Claim-to-source check

Each sentence that cites a source was compared with that source's abstract or
published summary:

| Statement in the paper | Cited | Check |
| --- | --- | --- |
| MPT: mean–variance portfolio selection | markowitz1952 | Supported |
| Optimal weights react strongly to errors in estimated means; small changes move weights to other assets | chopra1993, michaud1989 | Supported |
| Optimiser amplifies estimation error | michaud1989 | Supported ("error maximisation") |
| Estimated frontiers overstate later performance | broadie1993, kansmith2008 | Supported |
| Optimised rules rarely beat 1/N out of sample; EW as the standard benchmark | demiguel2009 | Supported |
| SLSQP solver in SciPy | virtanen2020scipy | Supported (SciPy 1.0 describes `scipy.optimize`, including SLSQP) |
| Bootstrap support is a frequency, not a probability | efron1996 | Supported (bootstrap proportions are not confidence levels without correction) |
| Bootstrap support for clades; later analysed and corrected | felsenstein1985, efron1996 | Supported |
| Stationary bootstrap preserves serial dependence | politis1994 | Supported |
| i.i.d. bootstrap | efron1979 | Supported |
| Proper scoring rules | brier1950, gneiting2007 | Supported |
| LMs misstate facts | ji2023 | Supported (hallucination survey) |
| Atomic-fact scoring against a knowledge source | min2023 | Supported |
| Claim verification over financial documents with tables | zhao2024findver | Supported (hybrid text and table documents) |
| Self-consistency hallucination detection | manakul2023 | Supported |
| Conformal factuality filtering of sub-claims | mohri2024 | Supported |
| Phrasing confidence changes reader reliance | kim2024 | Supported (replaced zhou2023, see above) |
| Reliability diagrams, ECE | guo2017 | Supported |
| Isotonic recalibration of classifier scores | zadrozny2002 | Supported |
| Selective classification trades coverage for accuracy | geifman2017 | Supported |
| Forecast comparison test; HAC variance | diebold1995, newey1987 | Supported |
| Industry portfolios; data source | famafrench1997, frenchlibrary | Supported |
| Journal system's figures (Sharpe 1.52/1.05 in sample, 1.92/1.43 walk-forward; PG/JNJ case; bootstrap of weight stability) | arora2026 | **Removed from the paper** together with the citation, at the authors' request. |
