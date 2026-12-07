"""Typed request, constants and identifiers shared by the review nodes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from agent.allocation import validate_allocation_input
from agent.preferences import Preferences


PROFILE_NAMES = ("low", "medium", "high")
PROFILE_LABELS = {"low": "Conservative", "medium": "Balanced", "high": "Growth"}
BUCKET_LABELS = {"conservative": "Conservative", "balanced": "Balanced", "growth": "Growth"}
MAX_QUESTION_CHARS = 2000

NEWS_STATUSES = ("not_requested", "no_eligible_holdings", "unavailable", "no_recent_items", "available")
EVENTS = ("earnings_or_guidance", "product_or_operations", "regulation_or_litigation",
          "financing_or_balance_sheet", "other_material_event")
EVIDENCE_STATUSES = ("reported", "conflicting")
TEMPLATES = ("selection", "holding", "allocation", "comparison", "risk", "news", "coverage", "concept")
PLAN_STATUSES = ("overview", "answered", "partial", "clarification_required", "unsupported")
REASON_CODES = ("missing_allocation", "ambiguous_scope", "missing_evidence", "outside_scope")


@dataclass(frozen=True)
class ReviewRequest:
    """Structured review input. Clients never supply weights, metrics or amounts per ticker.

    allocation_target names a fixed profile ("low", "medium", "high") or a
    candidate ID returned by an earlier review of the same snapshot and
    selection inputs. An allocation is computed only when both a target and an
    amount are present.
    """

    preferences: Preferences | None = None
    allocation_target: str | None = None
    amount: str | None = None
    currency: str = "USD"
    question: str | None = None
    include_news: bool = False
    use_llm: bool = False

    def __post_init__(self):
        if self.question is not None and (not isinstance(self.question, str) or not self.question.strip()
                                          or len(self.question) > MAX_QUESTION_CHARS):
            raise ValueError("Question must contain 1 to 2000 characters.")
        if self.amount is not None:
            validate_allocation_input(self.amount, self.currency)
        if self.allocation_target is not None and (not isinstance(self.allocation_target, str)
                                                   or not 1 <= len(self.allocation_target) <= 120):
            raise ValueError("Allocation target must be a profile name or a candidate ID.")
        for flag in ("include_news", "use_llm"):
            if not isinstance(getattr(self, flag), bool):
                raise ValueError(f"{flag} must be a boolean.")

    def selection_inputs(self) -> dict[str, Any]:
        """The inputs that determine the candidate list (not the question or flags)."""
        if self.preferences is None:
            return {"mode": "fixed_profiles"}
        return {"mode": "preferences", **self.preferences.to_dict()}


def snapshot_id(payload: dict[str, Any]) -> str:
    """Content hash of the analysis snapshot, excluding server-only fields."""
    public = {key: value for key, value in payload.items() if key != "metadata"}
    public["metadata"] = {key: value for key, value in payload["metadata"].items() if key != "dataset_path"}
    digest = hashlib.sha256(json.dumps(public, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return digest[:16]


def candidate_id(kind: str, name: str, frontier_index: int, snapshot: str, inputs: dict[str, Any]) -> str:
    """Bind a candidate to its snapshot and selection inputs.

    A stale ID (other snapshot, other preferences) no longer matches any
    candidate, so an allocation request cannot silently land on a different
    portfolio.
    """
    binding = hashlib.sha256(json.dumps({"snapshot": snapshot, "inputs": inputs}, sort_keys=True).encode())
    return f"{kind}.{name}.{frontier_index}.{binding.hexdigest()[:10]}"
