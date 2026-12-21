"""Three-layer verification of model-written explanation claims.

A model may write prose and report the typed claims it makes (the closed
language of ``claims``). The verifier applies, in order:

1. **Numeric grounding** (the existing check, reused from ``agent.guardrails``):
   every numeric token in the prose must appear in the source facts.
2. **Semantic truth**: every typed claim must be well formed and true for the
   estimated analysis. A correct figure attached to a wrong comparison or
   superlative passes layer 1 and fails here.
3. **Resampling robustness**: a true claim receives its resampling support and,
   when a calibrator fitted on an earlier period is supplied, a calibrated
   probability of out-of-sample validity. Claims at or above the family's
   threshold are *stated*; the rest are *qualified* with a sentence that
   Python writes from the measured support. The model never writes the
   qualifier or its number.

The verdict never changes a weight, return or covariance; it decides only how a
statement is presented.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from agent.guardrails import _numbers
from robust_claims.analysis import AnalysisState
from robust_claims.calibration import Isotonic
from robust_claims.claims import FAMILY, Claim, holds

STATED, QUALIFIED, REJECTED, MALFORMED = "stated", "qualified", "rejected", "malformed"


@dataclass
class ClaimVerdict:
    raw: dict
    claim: Claim | None
    label: str
    support: float | None = None
    probability: float | None = None
    rendered: str | None = None


@dataclass
class Verification:
    numeric_ok: bool
    ungrounded_numbers: list[str]
    verdicts: list[ClaimVerdict] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = {STATED: 0, QUALIFIED: 0, REJECTED: 0, MALFORMED: 0}
        for v in self.verdicts:
            out[v.label] += 1
        return out


def parse_claim(raw: dict, state: AnalysisState) -> Claim | None:
    """A typed claim from model output, or None if it is not in the language."""
    try:
        claim = Claim(str(raw["kind"]), tuple(str(a) for a in raw["args"]))
    except (KeyError, TypeError, ValueError):
        return None
    portfolios = set(state.weights)
    assets = set(state.assets)
    expected = {
        "largest_holding": ("p", "a"), "holds": ("p", "a"), "excludes": ("p", "a"),
        "concentrated": ("p",), "diversified": ("p",), "less_volatile": ("p", "p"),
        "largest_risk_contributor": ("p", "a"), "below_least_volatile": ("p",),
        "asset_less_volatile": ("a", "a"), "higher_return": ("p", "p"), "higher_sharpe": ("p", "p"),
        "beats_risk_free": ("p",), "trails_risk_free": ("p",), "asset_higher_return": ("a", "a"),
    }[claim.kind]
    if len(claim.args) != len(expected):
        return None
    for value, role in zip(claim.args, expected):
        if (role == "p" and value not in portfolios) or (role == "a" and value not in assets):
            return None
    if len(set(claim.args)) != len(claim.args):
        return None
    return claim


def qualifier(support: float) -> str:
    pct = int(round(100 * support))
    return (f" This held in {pct}% of resampled histories of the estimation window, so it may "
            f"reflect this particular sample rather than a persistent feature.")


def verify(answer: str, source_text: str, raw_claims: list[dict], state: AnalysisState,
           support_of, calibrators: dict[str, Isotonic] | None = None,
           thresholds: dict[str, float] | None = None, default_threshold: float = 0.9) -> Verification:
    """Verify prose and typed claims against ``state``.

    ``support_of(claim) -> float`` returns the resampling support of a claim that
    is true in ``state``; ``calibrators`` map a family to an isotonic map from
    support to validity probability; ``thresholds`` give the per-family
    statement threshold on that probability (or on raw support if no
    calibrator is supplied).
    """
    unsupported = sorted(_numbers(answer) - _numbers(source_text))
    result = Verification(numeric_ok=not unsupported, ungrounded_numbers=unsupported)
    seen: set[Claim] = set()
    for raw in raw_claims:
        claim = parse_claim(raw, state)
        if claim is None:
            result.verdicts.append(ClaimVerdict(raw, None, MALFORMED))
            continue
        if claim in seen:
            continue
        seen.add(claim)
        if not holds(claim, state):
            result.verdicts.append(ClaimVerdict(raw, claim, REJECTED))
            continue
        s = float(support_of(claim))
        family = FAMILY[claim.kind]
        p = float(calibrators[family].predict(np.array([s]))[0]) if calibrators else s
        tau = (thresholds or {}).get(family, default_threshold)
        if p >= tau:
            result.verdicts.append(ClaimVerdict(raw, claim, STATED, s, p, claim.statement()))
        else:
            result.verdicts.append(ClaimVerdict(raw, claim, QUALIFIED, s, p, claim.statement() + qualifier(s)))
    return result
