# Reproducibility Guide

Everything below runs from the repository root with the project virtual
environment active (`source .venv/bin/activate`). Python 3.13, numpy, pandas,
scipy, matplotlib and pyarrow are the only requirements for the deterministic
study; the LLM study additionally needs `agent/requirements.txt` and a
`GROQ_API_KEY` in `.env` (git-ignored).

## 1. Data

The frozen snapshot used in the paper is committed:

```
data/external/french/ff10_daily.parquet   # 10 industries + RF, 1926-07-01 .. 2026-10-30
data/external/french/ff30_daily.parquet   # 30 industries + RF
data/external/french/MANIFEST.json        # SHA-256 of source ZIPs and Parquet files, CRSP vintage 202610
```

The French data library revises history, so re-downloading may not reproduce
the paper exactly. To rebuild the snapshot (the only network step):

```bash
python -m experiments.robust_claims.fetch_french            # downloads
python -m experiments.robust_claims.fetch_french --source DIR  # from saved ZIPs
```

Compare the `parquet_sha256` values with the committed manifest. The ten-stock
case study (`system10`) needs `data/raw/stock_prices.parquet`, which is
git-ignored: daily adjusted closing prices (Yahoo Finance, `auto_adjust=True`)
of AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, JNJ, XOM and PG from 2021-01-04 to
2025-12-31 (1,255 trading days), with a constant 4% risk-free rate. It is
created by `python -m src.download_data`, a network step that should be run only
deliberately; Yahoo revises adjusted prices, so a new download may differ.

## 2. Tests

```bash
python -m pytest tests/robust_claims -q   # 18 offline tests for the new package
python -m pytest -q                       # whole repository
```

## 3. Walk-forward studies (deterministic, ~45 min on 8 cores)

```bash
for c in ff10_main system10 ff10_w252 ff30_robust; do
  python -m experiments.robust_claims.run_walkforward \
    experiments/robust_claims/configurations/$c.json --workers 8
done
```

Seeds derive from `SeedSequence([seed, date index, scheme index])`, so results
are identical for any number of workers. Each run writes
`experiments/robust_claims/results/<name>/{claims.parquet,dates.json,config.json}`.

## 4. Analysis, tables and figures

```bash
python -m experiments.robust_claims.analyse_results   # results/summary.json, figures
python -m experiments.robust_claims.figures           # figures only; summary.json untouched
python -m experiments.robust_claims.diagram           # framework diagram
python -m experiments.robust_claims.make_tables       # LaTeX tables for the paper
```

## 5. LLM study (live, optional)

```bash
python -m experiments.robust_claims.llm_study run     # 20 Groq requests, temperature 0
python -m experiments.robust_claims.llm_study score   # offline; re-scores saved outputs
```

`results/llm_study/raw.json` stores the prompts' public market statistics and
the model's replies; it contains no credentials. Re-running `run` will not
reproduce the replies exactly (hosted inference is not bit-reproducible), but
`score` reproduces every reported number from the saved replies.

Status: both attempts (2026-12-22 and 2026-12-24) were rejected by the provider
(`authentication_failed`); they are archived as
`results/llm_study/attempt_*_authentication_failed.json` and the paper reports
no model results.

## 6. Paper

```bash
cd conference_research/springer_paper
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

or upload `conference_research/Springer_Conference_Paper_Overleaf.zip` to
Overleaf (pdfLaTeX).
