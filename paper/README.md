# FinanceAI paper

LaTeX source, figures and reproducible experiments for
*FinanceAI: An Integrated Portfolio Optimization and Grounded Generative AI
Framework for Investor Decision Support*.

## Compile

```bash
cd paper
pdflatex main && bibtex main && pdflatex main && pdflatex main
# or: latexmk -pdf main.tex
```

Overleaf: upload `main.tex`, `references.bib` and the `figures/` folder; the
default pdfLaTeX compiler works. Packages used are all in TeX Live
(`newtx`, `natbib`, `subcaption`, `booktabs`, `tabularx`, `hyperref`).

Author names, affiliation and e-mails in `main.tex` are placeholders.

## Layout

| Path | Contents |
| --- | --- |
| `main.tex` | Manuscript |
| `references.bib` | Bibliography (only cited entries are printed) |
| `figures/` | Figures 1-6 (PDF for vector figures, PNG for screenshots) |
| `results/` | Raw experiment outputs (JSON/CSV) behind every number in the paper |
| `experiments/` | Scripts that regenerate `results/` and `figures/` |

## Reproduce

From the repository root with `.venv` active and the agent/API requirements
installed:

```bash
python paper/experiments/portfolio_experiments.py   # Tables 2, 3, 5; Figures 3 and 6 (offline)
python paper/experiments/diagrams.py                # Figures 1, 2 and 4 (offline)
python paper/experiments/llm_experiments.py stress  # guardrail stress test (offline)
python paper/experiments/llm_experiments.py run     # live Groq calls; needs GROQ_API_KEY
python paper/experiments/llm_experiments.py score   # scores the saved live outputs (offline)

# API latency and dashboard screenshots need the API on :8000 and the built dashboard on :3000
python paper/experiments/api_latency.py
node paper/experiments/capture_dashboard.cjs
```

The experiment scripts only consume `src/` and `agent/`; the Ledoit-Wolf and
EWMA covariance estimators used for the sensitivity study live in
`experiments/common.py` and are not part of the deployed baseline.

`results/llm_manual_annotation.json` records the hand classification of every
figure that the automatic check could not match to the analysis.
