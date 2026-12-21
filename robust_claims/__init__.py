"""Resampling-qualified explanation claims for long-only mean-variance portfolios.

This package studies a question the grounded explainer in ``agent/`` does not
answer: a statement about an optimised portfolio can be numerically grounded and
true for the estimated analysis, yet be an artefact of the particular sample. The
package

* defines a closed, typed claim language whose every claim is a deterministic
  predicate over an analysis state (``claims``);
* re-runs the unchanged baseline optimiser (``src.optimizer``) on resampled return
  histories and scores each claim by the share of resamples in which it still
  holds (``resampling``, ``scoring``);
* measures, out of sample, whether claims persist or are realised (``outcomes``),
  and how well each score predicts that (``calibration``);
* verifies model-written claims in three layers: numeric grounding, semantic
  truth and resampling robustness (``verifier``).

Dependency direction follows AGENTS.md: this package imports ``src`` (and
``agent.guardrails`` for the numeric check); nothing in ``src`` or ``agent``
imports it. It never alters weights, returns, covariances or constraints.
"""

TRADING_DAYS = 252
