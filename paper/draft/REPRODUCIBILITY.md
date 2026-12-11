# Supplementary technical documentation: reproducing the results

This file holds the execution details removed from Appendix B of the manuscript.
All paths are relative to the repository root. Use the virtual environment
described in the root `README.md` (`pip install -r requirements.txt`, plus
`agent/requirements.txt` and `api/requirements.txt` for the agent, review and API results).

## Provenance

| Item | Value |
| --- | --- |
| Code revision of the reported deterministic results | `81aa5f7` |
| Dataset | `data/raw` frozen Parquet, 4 Jan 2021 – 31 Dec 2025, 1,255 trading days |
| Dataset SHA-256 | `b635446d…f326` (full value in `paper/draft/results/environment.json`) |
| Environment (this revision) | Windows 11, Intel, 8 logical cores; Python 3.11.3, NumPy 2.4.6, pandas 3.1.2, SciPy 1.17.1, LangGraph 1.2.25 |
| Quick-explanation model | `openai/gpt-oss-20b` on Groq (Responses API), temperature 0, reasoning effort low (look-up) / medium (plan); one run before 5 Dec 2026 |
| Review model mode | `openai/gpt-oss-120b` via LangChain `ChatGroq`, strict JSON schema, temperature 0; run 7 Dec 2026 |
| Random seeds | bootstrap 7 (`paper/experiments/portfolio_experiments.py`), stress test 11 (`paper/experiments/llm_experiments.py`) |

Never run `python -m src.download_data` to reproduce these results: it re-downloads
prices and would replace the dataset whose hash is recorded above.

## Commands

| Result | Command | Output |
| --- | --- | --- |
| In-sample, walk-forward, bootstrap, numerical consistency (Tables 2, 3, 6, 8) and fault injection (`SUPPLEMENTARY_EVALUATION.md` S1) | `python paper/draft/experiments/rerun_offline.py` | `paper/draft/results/portfolio_results.json`, `guardrail_stress.json`, `environment.json` |
| Service latency (no longer reported in the paper) | `python paper/draft/experiments/rerun_api_latency.py` | `paper/draft/results/api_latency.json` |
| Data tables (Tables 1, 2, 3, 5) | `python paper/draft/experiments/make_tables.py` | `paper/draft/tables/*.tex` |
| Figures 1, 2, 4–8 | `python paper/draft/experiments/make_figures.py` | `paper/draft/figures/` |
| Figure 3 (covariance heatmap) | `python paper/draft/experiments/make_covariance_heatmap.py` | `paper/draft/figures/fig3_*`, `results/covariance_matrix.csv` |
| Offline review benchmark (`SUPPLEMENTARY_EVALUATION.md` S2.1) | `python -m benchmarks.portfolio_review` | `paper/draft/results/review_benchmark_offline_all.json` |
| Covariance study (Appendix A) | `python paper/experiments/covariance_study.py` | `paper/results/covariance_study.json` |
| Expected-return study (Table 3B, Appendix A) | `python -m forecast.experiment` | `forecast/results/results.json` |
| Live LLM comparison (Table 4; needs `GROQ_API_KEY` in `.env`) | `python paper/experiments/llm_experiments.py run` | `paper/results/llm_scores.json` |
| Check quoted figures against results (59 checks) | `python paper/draft/experiments/verify_claims.py` | `paper/draft/results/claims_check.json` |
| Word and reference count | `python paper/draft/experiments/count_words.py` | stdout |
| Compile the manuscript | `tectonic -X compile main.tex` in `paper/draft/` | `paper/draft/main.pdf` |

## Verification reports

- `CODE_VERIFICATION.md`: manuscript statements and equations checked against the implementation and artifacts.
- `REFERENCE_VERIFICATION.md`: bibliographic identity and claim support for all 56 references.
- `SUPPLEMENTARY_EVALUATION.md`: fault-injection and review-benchmark counts removed from the paper.
- `SUBMISSION_AI_DISCLOSURE.md`: AI-use statement and where each publisher requires it.

## Known limits

- The model-mode review benchmark (`SUPPLEMENTARY_EVALUATION.md` S2.2) is reported from the
  root `README.md` (results dated 7 Dec 2026); its per-case JSON is git-ignored and absent.
- Hosted model outputs are not identical across runs at temperature 0, so the
  live comparison cannot be repeated exactly.
- Profile walk-forward rows depend on where SLSQP fails near the top of the
  frontier; Table 8 records the difference between two environments.
