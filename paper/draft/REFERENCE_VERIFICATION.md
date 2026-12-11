# Reference verification report (revision 3)

This report is for the authors' verification. It must not be included in the paper.

Checks performed on 11 December 2026:

- **Identity.** Each entry was compared with the Crossref record for its DOI: title,
  authors, year, journal, volume, issue and pages.
- **arXiv entries.** The arXiv API was queried for every arXiv entry.
- **Gaps.** Where neither source applied, I checked OpenAlex, the ACL Anthology, the
  NeurIPS proceedings (BibTeX), the SciPy source and documentation, or the
  publisher's own web page.
- **Claim support.** Each citing sentence was checked against the work's abstract,
  fetched from OpenAlex, arXiv or the publisher. Where no abstract was retrievable,
  the claim was checked against the work's well-established content; those rows
  say "full text not accessed".

I did not read full texts. JSTOR, SSRN and OpenReview blocked automated access.

Status in the "Existence verified" column:

- **Yes**: identity confirmed against an authoritative record.
- **Yes (secondary)**: confirmed only through citing works or an index record.
- **Partly**: the source exists, but some bibliographic detail could not be confirmed.

No reference was found to be fabricated. One uncited entry was removed: LangGraph,
a software citation left over after the orchestration-library sentence was deleted.
Numbering follows the compiled bibliography (56 entries).

| # | Publication title | Existence verified | DOI or official source | Supports cited claim | Correction required |
|---|---|---|---|---|---|
| 1 | Markowitz (1952), Portfolio Selection, J. Finance 7(1):77–91 | Yes (Crossref, OpenAlex) | 10.1111/j.1540-6261.1952.tb01525.x | Yes: introduced mean–variance portfolio selection (full text not accessed) | DOI added |
| 2 | Tobin (1958), Liquidity Preference as Behavior Towards Risk, Rev. Econ. Stud. 25(2):65–86 | Yes (Crossref; end page via OpenAlex) | 10.2307/2296205 | Yes: two-fund separation with a riskless asset (full text not accessed) | DOI added |
| 3 | Sharpe (1964), Capital Asset Prices…, J. Finance 19(3):425–442 | Yes (Crossref, OpenAlex) | 10.1111/j.1540-6261.1964.tb02865.x | Yes: CAPM built on separation (full text not accessed) | DOI added |
| 4 | Sharpe (1994), The Sharpe Ratio, J. Portfolio Mgmt 21(1):49–58 | Yes (Crossref) | 10.3905/jpm.1994.409501 | Yes: definition of the ratio | DOI added |
| 5 | Kolm, Tütüncü & Fabozzi (2014), 60 Years of Portfolio Optimization, EJOR 234(2):356–371 | Yes (Crossref) | 10.1016/j.ejor.2013.10.060 | Yes: review of practical extensions such as costs, cardinality and robustness (abstract not retrievable; title and content consistent) | DOI added |
| 6 | Merton (1980), On Estimating the Expected Return on the Market, JFE 8(4):323–361 | Yes (Crossref) | 10.1016/0304-405X(80)90007-0 | Yes: means estimated far less precisely than variances (full text not accessed) | DOI added |
| 7 | Best & Grauer (1991), On the Sensitivity of Mean-Variance-Efficient Portfolios…, RFS 4(2):315–342 | Yes (Crossref) | 10.1093/rfs/4.2.315 | Yes: weights highly sensitive to means (title and established content) | DOI added |
| 8 | Chopra & Ziemba (1993), The Effect of Errors in Means, Variances, and Covariances…, JPM 19(2):6–11 | Yes (Crossref) | 10.3905/jpm.1993.409440 | Yes: the "about ten times" result for means vs variances is the paper's headline finding (full text not accessed) | DOI added |
| 9 | Michaud (1989), The Markowitz Optimization Enigma: Is 'Optimized' Optimal?, FAJ 45(1):31–42 | Yes (Crossref) | 10.2469/faj.v45.n1.31 | Yes: the abstract describes MV optimisation's "tendency to maximize the effects of errors" | DOI added |
| 10 | DeMiguel, Garlappi & Uppal (2009), Optimal Versus Naive Diversification…, RFS 22(5):1915–1953 | Yes (Crossref) | 10.1093/rfs/hhm075 | Yes: 14 models, 7 datasets, none consistently better than 1/N (established content) | DOI added |
| 11 | Pelster & Val (2024), Can ChatGPT Assist in Picking Stocks?, FRL 59:104786 | Yes (Crossref) | 10.1016/j.frl.2023.104786 | Yes: abstract reports a positive correlation of GPT-4 ratings with future returns | DOI added |
| 12 | Ko & Lee (2024), Can ChatGPT Improve Investment Decisions?…, FRL 64:105433 | Yes (Crossref, IDEAS) | 10.1016/j.frl.2024.105433 | Yes: selections more diversified than random (abstract via SKKU repository) | DOI added |
| 13 | Lopez-Lira & Tang (2023), Can ChatGPT Forecast Stock Price Movements?…, arXiv:2304.07619 | Yes (arXiv) | arXiv:2304.07619 | Yes: headline sentiment predicts next-day returns (established content) | None. A journal version may exist; the authors may prefer to cite it |
| 14 | Romanko, Narayan & Kwon (2023), ChatGPT-Based Investment Portfolio Selection, Oper. Res. Forum 4(4):91 | Yes (Crossref; article number 91) | 10.1007/s43069-023-00277-6 | Yes: abstract matches all three statements | DOI added |
| 15 | Kim, Muhn & Nikolaev (2024), Financial Statement Analysis with LLMs, arXiv:2407.17866 | Yes (arXiv) | arXiv:2407.17866 | Yes: abstract says the model "outperforms financial analysts" at predicting the direction of earnings changes ("rival" is conservative) | None |
| 16 | Wu et al. (2023), BloombergGPT, arXiv:2303.17564 | Yes (arXiv; 9 authors match) | arXiv:2303.17564 | Yes: trained on a large proprietary corpus | None |
| 17 | Yang, Liu & Wang (2023), FinGPT, arXiv:2306.06031 | Yes (arXiv) | arXiv:2306.06031 | Yes: open-source financial LLM | None |
| 18 | Ji et al. (2023), Survey of Hallucination in NLG, ACM CSUR 55(12):1–38 | Yes (Crossref) | 10.1145/3571730 | Yes: intrinsic vs extrinsic hallucination (contradicts vs cannot be verified) is the survey's central taxonomy | DOI added; sentence now attributes this distinction to Ji et al. only |
| 19 | Huang et al. (2025), A Survey on Hallucination in LLMs…, ACM TOIS 43(2):1–55 | Yes (Crossref) | 10.1145/3703155 | Yes after correction. The original sentence credited Huang et al. with the intrinsic/extrinsic distinction; their taxonomy is factuality vs faithfulness. The abstract also covers the limits of retrieval-augmented LLMs | Sentence reworded; also cited for "retrieval reduces but does not remove unsupported claims"; DOI added |
| 20 | Kang & Liu (2023), Deficiency of LLMs in Finance: An Empirical Examination of Hallucination, arXiv:2311.15548 | Yes (arXiv) | arXiv:2311.15548 | Yes after correction. The abstract supports serious hallucination in financial tasks, including stock-price queries, and an evaluation of RAG and tool-based mitigation. It does not state that these "reduce but do not remove" hallucination | Sentence reworded to the abstract's findings |
| 21 | Chen et al. (2021), FinQA, EMNLP 2021, 3697–3711 | Yes (Crossref) | 10.18653/v1/2021.emnlp-main.300 | Yes: numerical reasoning over supplied financial reports remains far below experts | DOI added; wording made more precise |
| 22 | Islam et al. (2023), FinanceBench, arXiv:2311.11944 | Yes (arXiv) | arXiv:2311.11944 | Yes: GPT-4-Turbo with retrieval failed 81% of questions; weaknesses remain with evidence supplied | Wording: "answer numerical questions … incorrectly, even when the relevant evidence is supplied" |
| 23 | Jagannathan & Ma (2003), Risk Reduction in Large Portfolios…, J. Finance 58(4):1651–1683 | Yes (Crossref) | 10.1111/1540-6261.00580 | Yes: the no-short-sale constraint acts as covariance shrinkage | DOI added |
| 24 | Jorion (1986), Bayes-Stein Estimation for Portfolio Analysis, JFQA 21(3):279–292 | Yes (Crossref; end page not in Crossref or OpenAlex) | 10.2307/2331042 | Yes: shrinks means towards a common value (the minimum-variance portfolio mean) | DOI added; end page 292 not independently confirmed (JSTOR blocked) |
| 25 | Ledoit & Wolf (2004), A Well-Conditioned Estimator for Large-Dimensional Covariance Matrices, JMVA 88(2):365–411 | Yes (Crossref) | 10.1016/S0047-259X(03)00096-4 | Yes: shrinkage to a scaled identity with optimal intensity | DOI added |
| 26 | Ledoit & Wolf (2004), Honey, I Shrunk the Sample Covariance Matrix, JPM 30(4):110–119 | Yes (Crossref) | 10.3905/jpm.2004.110 | Yes: constant-correlation target | DOI added |
| 27 | J.P. Morgan/Reuters (1996), RiskMetrics Technical Document, 4th ed. | Yes (MSCI page "1996 RiskMetrics Technical Document": expanded from the May 1995 release, listed by MSCI 9 Jan 1997) | https://www.msci.com/research-and-insights/paper/1996-riskmetrics-technical-document | Partly verified. Popularisation of EWMA is established. The 0.94 daily decay was confirmed only through MSCI's later RiskMetrics material; the 1996 PDF body (behind a sign-up form) was not read | None to the entry; authors should confirm the 0.94 passage in the 1996 PDF |
| 28 | Patton (2011), Volatility Forecast Comparison Using Imperfect Volatility Proxies, J. Econometrics 160(1):246–256 | Yes (Crossref) | 10.1016/j.jeconom.2010.03.034 | Yes: QLIKE is robust to noisy proxies (established content) | DOI added |
| 29 | Diebold & Mariano (1995), Comparing Predictive Accuracy, JBES 13(3):253–263 | Yes (Crossref) | 10.1080/07350015.1995.10524599 | Yes | DOI added |
| 30 | Gu, Kelly & Xiu (2020), Empirical Asset Pricing via Machine Learning, RFS 33(5):2223–2273 | Yes (Crossref) | 10.1093/rfs/hhaa009 | Yes: trees and neural networks outperform linear models | DOI added |
| 31 | Welch & Goyal (2008), A Comprehensive Look at … Equity Premium Prediction, RFS 21(4):1455–1508 | Yes (Crossref) | 10.1093/rfs/hhm014 | Yes: most predictors fail out of sample | DOI added |
| 32 | Weber, Carl & Hinz (2024), Applications of Explainable AI in Finance…, Manag. Rev. Q. 74(2):867–907 | Yes (Crossref; online 2023) | 10.1007/s11301-023-00320-0 | Yes after correction. The abstract supports the well-studied areas, the recent preference for post-hoc methods and regulators' transparency demands. It does not mention the EU AI Act | "EU AI Act" removed; sentence now follows the abstract; DOI added |
| 33 | Portfolio Visualizer, Portfolio Optimization (web tool) | Yes (page loaded, HTTP 200; © 2026 SRL Global) | https://www.portfoliovisualizer.com/optimize-portfolio | Yes. Supported quotes: MVO, CVaR, risk parity and Black–Litterman offered; historical or user-entered expected returns; and "The optimization result does not predict what allocation would perform best outside the given time period". No AI features found | None |
| 34 | Portfolio Visualizer, Efficient Frontier (web tool) | Yes (HTTP 200) | https://www.portfoliovisualizer.com/efficient-frontier | Yes: frontier from historical returns or forward-looking assumptions. The out-of-period warning comes from [33], cited jointly | None |
| 35 | IBM (2017), Portfolio Optimization Service: Methodology Documentation | Yes (IBM-hosted PDF, 26 pages, dated 2017/08/11) | https://public.dhe.ibm.com/software/analytics/solutions/en/fintech/portfolio_optimization_methodology.pdf | Yes. The document states that the service "helps investment managers understand the optimal trade-offs between risk and reward" and is solved with "IBM ILOG CPLEX". It is labelled "Bluemix Experimental Services" | **Replaced.** The cited API reference (cloud.ibm.com/apidocs/portfolio-optimization) now redirects to HTTP 404. Text now says "experimental cloud … service, solved with CPLEX". Current availability is unknown |
| 36 | Bloomberg L.P. (2025), Bloomberg Advances Portfolio Analytics with Launch of AI Portfolio Commentary in PORT Enterprise | Yes (PR Newswire distribution of the Bloomberg release, 23 Sep 2025) | https://www.prnewswire.com/news-releases/bloomberg-advances-portfolio-analytics-with-launch-of-ai-portfolio-commentary-in-port-enterprise-302563062.html | Yes. The release combines "a portfolio's attribution data with media coverage from sources like Bloomberg News". It does not describe how generated numbers are verified, consistent with "N/D" in Table 7 | URL changed: bloomberg.com returns HTTP 403 to automated access. Part of the PR Newswire text was read through an extraction summary, not verbatim |
| 37 | BlackRock, The AI-Enabled Advisor: Harnessing Tech for Wealth Management (Aladdin blog) | Yes (HTTP 200) | https://www.blackrock.com/aladdin/discover/blog/ai-enabled-investor | Yes. Supported quotes: "Auto Commentary … a GenAI-powered feature within Aladdin Wealth"; "Guardrails were put in place…"; "first drafts that advisors can review, edit, and approve" | None. The page shows no publication date; the entry uses the access date |
| 38 | Janowski (2026), Morningstar Launches AI Assistant for Flagship Platform, WealthManagement.com, 9 Mar 2026 | Yes (HTTP 200) | https://www.wealthmanagement.com/artificial-intelligence/morningstar-launches-ai-assistant-for-direct-advisory-suite-platform | Yes: "a new AI assistant … embedded within Direct Advisory Suite" (beta) | Author and publication date added (previously corporate author) |
| 39 | Nie et al. (2024), A Survey of LLMs for Financial Applications, arXiv:2406.11903 | Yes (arXiv) | arXiv:2406.11903 | Yes after correction. The original list ("question answering, report generation") did not match the survey's categories | Reworded to "sentiment analysis, financial reasoning, time-series forecasting and agent-based trading" |
| 40 | Yu et al. (2023), FinMem…, arXiv:2311.13743 | Yes (arXiv; 9 authors) | arXiv:2311.13743 | Yes after correction. Layered memory is confirmed. "Risk profile" was imprecise; the abstract describes a profiling module and character setting | "risk profile" changed to "configurable character profile". The key says 2024 but the entry year is 2023 (the arXiv date); no change needed |
| 41 | Xiao et al. (2024), TradingAgents…, arXiv:2412.20138 | Yes (arXiv) | arXiv:2412.20138 | Yes: analysts, bull/bear researchers, traders and a risk-management team debate | None |
| 42 | Lewis et al. (2020), Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks, NeurIPS 33:9459–9474 | Yes (NeurIPS proceedings page and BibTeX; arXiv 2005.11401) | proceedings.neurips.cc (hash 6b493230205f780e1bc26945df7481e5) | Yes | None |
| 43 | Yao et al. (2023), ReAct, ICLR 2023 | Yes (arXiv 2210.03629: "v3 is the ICLR camera ready version"; 7 authors match) | arXiv:2210.03629 | Yes: interleaved reasoning and tool use | arXiv identifier added; OpenReview page blocked |
| 44 | Rashkin et al. (2023), Measuring Attribution in NLG Models, Comput. Linguist. 49(4):777–840 | Yes (ACL Anthology; Crossref) | 10.1162/coli_a_00486 | Yes: formalises attribution to identified sources | DOI added. Note: Crossref also holds an early-access record (10.1162/coli_a_00490, pp. 1–66); the issue version 00486 is cited |
| 45 | Min et al. (2023), FActScore, EMNLP 2023, 12076–12100 | Yes (Crossref) | 10.18653/v1/2023.emnlp-main.741 | Yes | DOI added |
| 46 | Dhuliawala et al. (2024), Chain-of-Verification…, Findings of ACL 2024, 3563–3578 | Yes (Crossref) | 10.18653/v1/2024.findings-acl.212 | Yes | DOI added |
| 47 | Kraft (1988), A Software Package for Sequential Quadratic Programming, DFVLR-FB 88-28 | Partly (SciPy documentation and SciPy source cite this report; no DOI exists) | SciPy `scipy.optimize` SLSQP reference list | Yes: SciPy's source states SLSQP was "originally developed by Dieter Kraft" | Institution expanded to "Deutsche Forschungs- und Versuchsanstalt für Luft- und Raumfahrt (DFVLR; now DLR)". SciPy names DLR; DFVLR was the 1988 name |
| 48 | Virtanen et al. (2020), SciPy 1.0…, Nature Methods 17(3):261–272 | Yes (Crossref) | 10.1038/s41592-019-0686-2 | Yes | Issue 3 and DOI added |
| 49 | Politis & Romano (1994), The Stationary Bootstrap, JASA 89(428):1303–1313 | Yes (Crossref) | 10.1080/01621459.1994.10476870 | Yes | DOI added |
| 50 | Jobson & Korkie (1981), Performance Hypothesis Testing with the Sharpe and Treynor Measures, J. Finance 36(4):889–908 | Yes (Crossref) | 10.1111/j.1540-6261.1981.tb04891.x | Yes | DOI added |
| 51 | Memmel (2003), Performance Hypothesis Testing with the Sharpe Ratio, Finance Letters 1:21–23 | Yes (secondary). OpenAlex has an SSRN record (2003, Memmel); Ledoit & Wolf (2008, JEF 15:850–859) cite it with these details | No DOI; SSRN page blocked (HTTP 403) | Yes: it is the standard reference for the corrected Jobson–Korkie test, as Ledoit & Wolf (2008) describe it | None. Primary source not accessed; the authors should confirm the page range from the journal issue |
| 52 | OpenAI (2025), gpt-oss-120b & gpt-oss-20b Model Card, arXiv:2508.10925 | Yes (arXiv) | arXiv:2508.10925 | Yes: identifies the models used | None |
| 53 | Harvey, Leybourne & Newbold (1997), Testing the Equality of Prediction Mean Squared Errors, IJF 13(2):281–291 | Yes (Crossref) | 10.1016/S0169-2070(96)00719-4 | Yes: small-sample correction to the DM test | DOI added |
| 54 | Ledoit & Wolf (2011), Robust Performance Hypothesis Testing with the Variance, Wilmott 2011(55):86–89 | Yes (Crossref) | 10.1002/wilm.10036 | Yes: studentised bootstrap test for variances | Volume 2011 and DOI added |
| 55 | Holm (1979), A Simple Sequentially Rejective Multiple Test Procedure, Scand. J. Statist. 6:65–70 | Yes (OpenAlex: SJS vol. 6, pp. 65–70, 1979) | JSTOR stable 4615733 (blocked to automated access); no DOI | Yes | None. Issue number (2) not confirmed by OpenAlex |
| 56 | Harris et al. (2020), Array Programming with NumPy, Nature 585(7825):357–362 | Yes (Crossref) | 10.1038/s41586-020-2649-2 | Yes | Issue 7825 and DOI added |

## Items not fully verified

- [27] RiskMetrics: the exact passage recommending λ = 0.94 in the 1996 document was
  not read.
- [51] Memmel: confirmed only through citing works and an index record.
- [55] Holm: issue number unconfirmed.
- [24] Jorion: end page unconfirmed.
- [2], [3] Tobin and Sharpe: end pages confirmed only through OpenAlex.
- [36] Bloomberg: the press-release text was read in part through an extraction
  summary.
- [35] IBM: the current availability of the IBM service is unknown.
- Claim support for foundational papers [1]–[10], [23], [28]–[31], [49], [50], [53]
  rests on their established content and titles, not on a fresh reading of the full
  text.
