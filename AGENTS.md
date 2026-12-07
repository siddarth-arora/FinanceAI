# Instructions for AI Coding Agents

This file is the repository-level working contract for AI coding agents. Read
`README.md` and the relevant source modules before proposing or making changes.

## Objective

Preserve this repository as a transparent, deterministic baseline
implementation of traditional Markowitz Modern Portfolio Theory. Future agentic
or service code may consume the baseline, but must not replace or silently
alter its numerical calculations.

## Non-negotiable boundaries

- Yahoo Finance access belongs only in `src/download_data.py`.
- `src.main`, `src.pipeline`, and all mathematical modules must run from the
  frozen local Parquet dataset without network access.
- Never make dataset download or overwrite implicit.
- Never parse CLI output or the PNG to obtain portfolio data.
- Consume structured results through `src.pipeline.run_mpt_analysis()`.
- Keep LLM, agent, RAG, prompt, tool-calling, and UI logic outside the baseline
  financial modules.
- Baseline modules must never import a future agentic/service package. The
  future layer may import `src.pipeline`; dependency direction is one-way.
- Do not use an LLM to calculate returns, covariance, portfolio metrics, or
  optimized weights. Use the deterministic functions in this repository.
- Do not add random-portfolio simulation to the baseline frontier.

## Financial contract

Unless a human explicitly approves and documents a change:

- Use simple percentage returns, not log returns.
- Estimate expected returns using historical arithmetic daily means.
- Estimate covariance using historical daily sample covariance. The only approved
  alternative is the documented opt-in `covariance_estimator="ledoit_wolf_cc"`;
  it must never become the default silently.
- Annualize both using 252 trading days.
- Require weights to sum to 1.
- Require every weight to remain between 0 and 1.
- Do not allow short selling or leverage.
- Use the configured annual risk-free rate for Sharpe calculations.
- Generate the efficient upper branch with constrained target-return
  optimization, beginning at GMV.

Historical expected returns are inputs estimated from the frozen sample. Never
label them as predictions, guaranteed returns, or personalized recommendations.

## Module ownership

| Module | Responsibility |
| --- | --- |
| `src/config.py` | Configurable parameters and paths only |
| `src/download_data.py` | Explicit Yahoo download, validation, and Parquet save |
| `src/data_loader.py` | Local Parquet loading and validation only |
| `src/returns.py` | Simple returns, expected returns, and covariance |
| `src/portfolio.py` | Pure portfolio return, variance, volatility, and Sharpe math |
| `src/optimizer.py` | Constrained GMV, Maximum Sharpe, target-return, and frontier optimization |
| `src/pipeline.py` | Reusable orchestration and structured result contract |
| `src/visualization.py` | Plotting only |
| `src/main.py` | Human-readable CLI and plot invocation |

Do not move formulas into `main.py`, plotting into optimizers, or acquisition
logic into the local pipeline.

## Integration instructions

Use this interface:

```python
from src.pipeline import run_mpt_analysis

result = run_mpt_analysis()
payload = result.to_dict()
```

The returned dictionary contains:

```text
metadata
annual_expected_returns
annual_covariance
portfolios.global_minimum_variance
portfolios.maximum_sharpe
efficient_frontier
```

Rules for consumers:

1. Treat all rates and weights as decimal numbers; `0.25` means 25%.
2. Use ticker-keyed weight mappings rather than relying on inferred ordering.
3. Preserve `metadata`, including dataset dates, trading days, risk-free rate,
   and constraints, when passing results downstream.
4. Use full-precision values for calculations. Round only in user-facing text.
5. Select candidates from `efficient_frontier`; do not invent or interpolate
   weights with an LLM.
6. Recalculate or validate any externally modified weights with
   `src.portfolio` before presenting them.
7. Clearly distinguish historical expected return from future realized return.
8. Do not mutate the frozen Parquet file during analysis.

The API (`api/`) follows this: it loads the payload once through
`agent.cache.load_analysis()` and calls the existing agent functions. It must not
duplicate the MPT workflow, must never accept client-supplied weights (resolve
portfolios by profile name or frontier index), must keep money as decimal
strings, and must strip `dataset_path` from every response with
`api.sanitize.public()` (the agent layer itself still needs the field).

`analytics/` holds deterministic display computations the dashboard needs
(breakdowns, correlations, rebased prices, the in-sample buy-and-hold
simulation). It may import `src` and `agent`; neither imports it. Any number it
adds must be labelled with its method (the simulation is hindsight, not a
forecast or backtest). `gui/` formats API values only and performs no
financial calculations.

`review/` is the multi-agent portfolio review behind `POST /api/portfolio-review`.
It may import `src`, `agent` and `analytics`; only `api/` imports it. It selects
existing frontier points through the agent selectors, never alters weights or
metrics, and its validator re-checks candidates and allocations against a fresh
deterministic selection. News (opt-in `include_news`) and Groq stages (opt-in
`use_llm`, called through LangChain's `ChatGroq` from `langchain-groq` with a
strict JSON schema at temperature 0) degrade only their own sections; never fetch article or
model-supplied URLs, and never send credentials, links or local paths to a model.

## Downstream implementation status and handoff

`agent/` contains deterministic profiles, fractional allocation, read-only tools,
and grounded explanations. Original profile/allocation commands and `--explain`
run offline. Only `--explain --llm` enables Groq Responses calls using the OpenAI
SDK, `GROQ_API_KEY`, and default model `openai/gpt-oss-20b`. Keep `.env` ignored;
never log credentials or provider error bodies. Optional dependencies belong in
`agent/requirements.txt`, not the baseline requirements.

`agent.graph.run_agent()` loads a cached pipeline snapshot (or an explicit
payload), builds profiles, optionally allocates, explains, then validates.
LangGraph orchestrates these nodes when installed; the same nodes can run
sequentially without it. Missing credentials/dependencies and invalid model
responses return a labelled general fallback. Baseline and allocation errors
must propagate. Do not present a fallback as answering a follow-up question.

`agent.tools.AnalysisTools` exposes only four read-only operations. The model
selects approved fact IDs; `explainer.py` renders their statements and
`guardrails.py` verifies the plan and exact output. Always preserve mandatory
profile metrics, warnings, provenance and disclaimer. Do not introduce financial
calculations in the model. Tool retrieval and
structured plans use separate Groq requests, bounded to two requests and four
tool calls per explanation; each request pins `temperature=0` and one
unreachable-provider attempt is retried, as is one malformed generation (Groq's
`tool_use_failed` / `json_validate_failed`), while a refusal (400 bad request,
auth, access, 404 unknown model, rate limit) is final. Strip local dataset paths
from model-bound tool data.

`gpt-oss` reasons in hidden tokens that share `MAX_OUTPUT_TOKENS`, so the
look-up request runs at `reasoning.effort="low"` and the plan request at
`"medium"`; `reasoning` is sent only to `openai/gpt-oss-*`, since Groq rejects
it elsewhere. The look-up request ends with `LOOKUP_STEP`, which forbids writing
the plan early. `GROQ_MODEL` must name a model the Groq Responses API serves
with strict structured output; others fail as `model_unavailable` or
`request_rejected`. Never put a length or count bound in `plan_schema`: Groq
checks it only after generation and discards the whole plan. Bounds belong in
`guardrails.py`, where exceeding them costs only the prose. At the provider
boundary `_trim_citations` keeps the first `MAX_SELECTED_FACTS` distinct IDs, and
`_cite_allocation` cites the `allocation` fact when the user's own amount is the
only ungrounded figure, making room only by dropping a figure-free fact. Neither
admits a number the cited facts do not contain.

`explainer.CONCEPTS` holds fixed method statements (what MPT, the frontier,
volatility, Sharpe, in-sample hindsight and the constraints mean) so that a
question about meaning or method is answerable without model prose. They are
definitions only: a concept must never contain a measurement, and tests enforce
this. `explainer.concept_matches()` is a deterministic keyword floor over them.
`run_agent` applies it only when a question exists and the plan would otherwise
not address it — because model selection is not reproducible even at
`temperature=0` — and never over an `unsupported` verdict. The floor also applies
to a fallback plan, but `question_answered` stays false whenever the mode is not
`llm`, so a fallback is still never presented as answering the question.
`explainer.request_context()` tells the model which profile, amount and emphasis
the user chose, so a question can be answered about their own selections; it
carries no figures and the renderer never reads it.

A question may be answered in the model's own words. `plan_schema(..., with_answer=True)`
adds an `answer` string, requested only when a question is present, and
`guardrails.validate_answer()` admits it only when every numeric token in it
appears in the facts that same plan cites — checked against the cited facts, not
the whole catalogue, so prose cannot quote a figure the reader is never shown.
Rounding, converting or combining figures therefore fails, by design. A rejected
answer costs only the prose: the fact selection still renders, `answer_rejected`
names the reason, and the UI says the wording was discarded. `explanation.text`
remains the Python-rendered grounding and is still the only source of displayed
figures; `explanation.answer` is additive. Do not let model prose reach the
reader unvalidated, and do not widen the allowed-number set to make a model
answer pass.

A question narrows the mandatory block to warnings for options the answer
actually discusses, plus provenance, any infeasible-window report and the
disclaimer (`mandatory_facts(facts, cited)`); an overview keeps the full block.
Risk disclosure is focused this way, never dropped.

Consumers should use `select_profiles(run_mpt_analysis().to_dict())` and
`ProfileResult.to_dict()` rather than parsing the profile CLI. Preserve the
profile's metadata, selection rule, diversification diagnostics, warnings, and
disclaimer when passing it downstream. Profiles may overlap, and medium is a
sampled approximation to Maximum Sharpe, not necessarily the exact optimum.

The fractional allocation interface is
`agent.allocation.allocate_amount(amount, currency, payload, profile_name)`.
It selects profiles through the validated payload, and serializes money as
decimal strings while leaving rates and weights numeric. Keep target weights
unchanged and distinguish calculated amounts from rounded display amounts. Currency input must not imply an FX
conversion or live-price lookup. `AllocationResult.to_dict()` provides precise
`target_amounts` and a separate `display` view that reconciles minor units with
largest-remainder rounding. Display normalization, rounding, or dust grouping
must never change the target weights or historical metrics. Display amounts are
not effective traded weights. Whole-share allocation remains an optional
later extension requiring effective-weight validation as described above.

LLM orchestration belongs in `agent/` or a separate service, with its
dependencies separate from the baseline requirements. Its role may include
explaining tradeoffs, filtering already-computed efficient candidates, and
formatting results. It must not silently change weights, constraints, expected
returns, covariance, or the configured risk-free rate. Additional providers or
models need explicit configuration and their own compatibility checks.

See `ROADMAP.md` for completed and planned milestones. Continue the established
workflow of small validated commits on `feature/ai-agentic-features`; update the
README and roadmap when a milestone changes the supported behavior.

## Required checks before completing a change

Run from the repository root with the virtual environment active:

```bash
python -m pytest -v
python -m src.main
git diff --check
git status
```

For API, analytics or dashboard changes, also run:

```bash
python -m pytest tests/api tests/analytics -v      # needs api/requirements.txt
cd gui && npm run lint && npm run typecheck && npm test && npm run build
```

Regenerate `gui/lib/api/schema.d.ts` (`npm run gen:api` with the API running)
whenever an API schema changes.

For programmatic-contract changes, also verify JSON serialization:

```bash
python -c "import json; from src.pipeline import run_mpt_analysis; json.dumps(run_mpt_analysis().to_dict()); print('JSON contract valid')"
```

Before changing configuration or a financial formula:

1. State the current assumption.
2. Explain the proposed assumption and its financial effect.
3. Update tests and documentation in the same change.
4. Confirm whether the frozen dataset must be regenerated.

Do not claim completion if optimization failed, target returns were not met,
weights violate constraints, tests fail, or documentation no longer matches the
result schema.
