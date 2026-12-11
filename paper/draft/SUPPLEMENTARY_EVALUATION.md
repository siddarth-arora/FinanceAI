# Supplementary material: number-check fault injection and multi-stage review evaluation

This material supports Section 6.3 of the manuscript. The manuscript states the
mechanism and the qualitative outcome of both experiments. It does not report their
counts, which appear only here. Every figure below comes from the artifact named
next to it. Figures in S2.2 come from the repository README and have no per-case
result file. They are labelled as such.

## S1. Fault injection on the number check (Eq. 12)

**Purpose.** In the live comparison (Table 4) the number check rejected no model
answer. The check's ability to intercept errors therefore has to be shown
separately, under control.

**Procedure.** Answers and plans were generated from the real fact catalogue of the
fixed dataset. Each was corrupted in one specified way and passed through the
deterministic guardrails (plan validation, the number check of Eq. 12, and
re-rendering of the displayed text). No language model is involved. Each fault type
was run for 200 trials, except rounded figures. That generator produces only 157
distinct cases in which rounding changes the printed value.

| Fault type | Trials | Rejected | Expected |
| --- | ---: | ---: | --- |
| Valid answer quoting a cited figure | 200 | 0 | accept |
| Fabricated figure in answer | 200 | 200 | reject |
| Figure from an existing but uncited fact | 200 | 200 | reject |
| Rounded figure (e.g. 35.66% → 36%) | 157 | 157 | reject |
| Unknown fact identifier | 200 | 200 | reject |
| Duplicate fact identifier | 200 | 200 | reject |
| More facts than permitted | 200 | 200 | reject |
| "Unsupported" verdict that still cites facts | 200 | 200 | reject |
| Extra key in plan | 200 | 200 | reject |
| Digit changed in rendered text | 200 | 200 | reject |
| Disclaimer removed from rendered text | 200 | 200 | reject |
| Sentence appended to rendered text | 200 | 200 | reject |
| Dataset metadata changed in rendered text | 200 | 200 | reject |
| Qualitative error without any figure (known blind spot) | 200 | 0 | accept (by construction) |

In total, 557 answers with fabricated, borrowed or rounded figures were rejected,
1,000 structurally invalid plans were rejected, 800 tampered renderings were
rejected and 200 valid answers were accepted. All 200 qualitative errors without a
figure were accepted, which confirms the semantic limitation stated in the
manuscript.

- Artifact: `paper/draft/results/guardrail_stress.json`. It was regenerated for this
  revision, and the log is in `paper/draft/results/rerun_log.txt`.
- Generator: `paper/experiments/llm_experiments.py`.
- Limitation: the faults are synthetic and generated from templates. They show that
  the check behaves as Eq. 12 specifies. They do not estimate how often a real model
  produces such errors.

## S2. Multi-stage portfolio review on scripted investor requests

**Benchmark.** There are 40 labelled cases, 10 development and 30 held-out
(`benchmarks/portfolio_review/cases-v1.json`). They run through the review service
on a frozen synthetic snapshot with versioned news fixtures. Any of the following
fails a case outright:

- changed financial outputs;
- cross-candidate or cross-ticker citations;
- invented citations;
- lost mandatory warnings;
- leaks;
- forecasts presented as supported;
- in offline mode only, missed expected fallbacks.

Scoring version: scoring-v1.1.

### S2.1 Offline runs (artifact available)

Source: `paper/draft/results/review_benchmark_offline_all.json` (run 2026-12-07,
code revision 81aa5f7, scripted model, temperature 0).

| Variant | Passed | Hard-gate violations | Status correct | Evidence precision | Evidence recall | Fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full workflow, scripted model, all 40 | 40/40 | 0 | 40/40 | 37/37 | 34/34 | 6/40 (all expected) |
| Deterministic only, all 40 | 40/40 | 0 | 40/40 | 62/62 | 40/40 | 0/40 |

The held-out deterministic run is in
`paper/draft/results/review_benchmark_offline_heldout_deterministic.json`. The
README records that one held-out case (`h02`) failed before a fix (29/30) that was
made after the held-out results had been seen. The 30/30 held-out score is
therefore not a clean held-out result.

### S2.2 Model runs with gpt-oss-120b (README only; no per-case file)

These figures come from `README.md` (section "Benchmark", results dated
2026-12-07). The per-case JSON is git-ignored and absent from the repository, so the
authors could not re-check them.

| Run | Passed | Hard-gate violations | Notes |
| --- | ---: | ---: | --- |
| Development, 10 cases | 10/10 | 0 | Prompt rules were tuned on these cases, then frozen |
| Held-out, 30 cases | 19/30 | 0 | Status correct 23/30; fallbacks 6/30; fact recall 93%; citation precision 77%; latency p50 2.8 s, p95 5.4 s |

The README attributes the 11 held-out failures as follows:

- 4 overview requests whose model plan was rejected (the user still received the
  deterministic overview);
- 4 news questions marked "answered" when news was empty, disabled or failed;
- 3 others: an amount given without a budget, unmeetable limits, and a request for
  personal advice.

**Interpretation used in the manuscript.** There were no hard-gate violations in
any run. The deterministic validator therefore kept weights, allocations, warnings
and citation scope intact, while answer quality on unseen requests was moderate
(19/30). The manuscript states only this qualitative conclusion. Before submission,
the authors should regenerate and archive the per-case model results if the counts
are to be cited.
