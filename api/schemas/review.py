"""Typed request and response for POST /api/portfolio-review."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from api.schemas.common import Currency, Diversification, Metadata, Money, StrictModel, Weights
from api.schemas.profiles import BucketWindow, FrontierRange, PreferencesOut
from api.schemas.requests import PreferencesRequest
from api.schemas.responses import AllocationDisplay


NewsStatus = Literal["not_requested", "no_eligible_holdings", "unavailable", "no_recent_items", "available"]
Event = Literal["earnings_or_guidance", "product_or_operations", "regulation_or_litigation",
                "financing_or_balance_sheet", "other_material_event"]
Template = Literal["selection", "holding", "allocation", "comparison", "risk", "news", "coverage", "concept"]
PlanStatus = Literal["overview", "answered", "partial", "clarification_required", "unsupported"]
ReasonCode = Literal["missing_allocation", "ambiguous_scope", "missing_evidence", "outside_scope"]


class PortfolioReviewRequest(StrictModel):
    """Structured inputs only. Clients never send weights, metrics or per-ticker amounts.

    allocation_target is a profile name (low/medium/high, only without
    preferences) or a candidate ID returned by an earlier review. An allocation
    is computed only when both allocation_target and amount are given.
    """

    preferences: PreferencesRequest | None = None
    allocation_target: str | None = Field(default=None, min_length=1, max_length=120, pattern=r"^[a-z0-9._]+$")
    amount: Money | None = None
    currency: Currency = "USD"
    question: str | None = Field(default=None, min_length=1, max_length=2000)
    include_news: bool = False
    use_llm: bool = False


class CandidateSelection(BaseModel):
    rule: str
    description: str


class UnmetLimit(BaseModel):
    limit: Literal["max_volatility", "min_expected_return"]
    requested: float
    candidate_value: float


class ReviewCandidate(BaseModel):
    id: str
    key: str
    label: str
    kind: Literal["profile", "bucket", "illustration"]
    name: str
    frontier_index: int
    weights: Weights
    expected_return: float
    volatility: float
    variance: float
    sharpe_ratio: float
    selection: CandidateSelection
    warnings: list[str]
    overlaps_with: list[str]
    diversification: Diversification
    highlighted: bool
    meets_limits: bool | None
    unmet_limits: list[UnmetLimit]


class ReviewAllocation(BaseModel):
    candidate_id: str
    mode: Literal["fractional"]
    amount: str
    currency: Currency
    frontier_index: int
    weights: Weights
    target_amounts: dict[str, str]
    numerical_residual: str
    display: AllocationDisplay
    notice: str


class RiskFact(BaseModel):
    id: str
    kind: Literal["risk", "metric", "holding", "warning", "preference_breach"]
    candidate_id: str
    method: str
    text: str
    ticker: str | None = None
    sector: str | None = None
    metric: str | None = None
    value: float | None = None
    warning: str | None = None


class ComparisonFact(BaseModel):
    id: str
    kind: Literal["comparison"]
    candidates: list[str]
    metric: Literal["volatility", "expected_return", "sharpe_ratio"]
    method: str
    values: dict[str, float]
    text: str


class ReviewRisk(BaseModel):
    by_candidate: dict[str, list[RiskFact]]
    comparisons: list[ComparisonFact]
    methods: dict[str, str]


class NewsArticle(BaseModel):
    article_id: str
    tickers: list[str]
    headline: str
    source: str
    published_at: str
    url: str | None
    summary: str | None = None


class NewsCoverage(BaseModel):
    ticker: str
    status: Literal["available", "no_recent_items"]
    article_count: int
    latest_published_at: str | None


class FindingEvidence(BaseModel):
    article_id: str
    field: Literal["headline", "summary"]
    span: str
    source: str
    published_at: str
    url: str | None


class NewsFinding(BaseModel):
    id: str
    ticker: str
    event: Event
    event_label: str
    evidence_status: Literal["reported", "conflicting"]
    evidence: list[FindingEvidence]
    monitor: str


class NewsInterpretation(BaseModel):
    mode: Literal["not_applicable", "not_requested", "llm", "failed"]
    reason: str | None
    accepted: int
    rejected: dict[str, int]


class ReviewNews(BaseModel):
    status: NewsStatus
    reason: str | None
    provider: str | None
    retrieved_at: str | None
    window_start: str | None
    window_end: str | None
    freshness_label: str | None
    confirmed_delay_minutes: int | None
    eligible_tickers: list[str]
    coverage: list[NewsCoverage]
    articles: list[NewsArticle]
    findings: list[NewsFinding]
    interpretation: NewsInterpretation
    dropped: dict[str, int]
    summary_for_model: bool
    publish_summary: bool


class ReviewBlock(BaseModel):
    template: Template
    title: str
    fact_ids: list[str]
    text: str


class MandatoryFact(BaseModel):
    id: str
    text: str


class ReviewExplanation(BaseModel):
    status: PlanStatus
    reason_codes: list[ReasonCode]
    blocks: list[ReviewBlock]
    notices: list[str]
    mandatory_fact_ids: list[str]
    mandatory: list[MandatoryFact]
    provenance: str
    limitations: str
    disclaimer: str
    text: str
    mode: Literal["deterministic", "llm", "fallback"]
    fallback_reason: str | None
    question: str | None
    question_answered: bool
    model: str | None


class ReviewProvenance(BaseModel):
    metadata: Metadata
    snapshot_id: str
    as_of: str
    selection_inputs: dict[str, Any]
    disclaimer: str


class ReviewUsage(BaseModel):
    model_calls: int
    retries: int
    input_tokens: int
    output_tokens: int
    stages: list[dict[str, Any]]
    latency_ms: float


class PortfolioReviewResponse(BaseModel):
    status: Literal["ok", "infeasible"]
    reason: str | None
    rule: Literal["fixed_profiles", "preference_buckets"]
    preferences: PreferencesOut | None
    frontier_range: FrontierRange | None
    window: BucketWindow | None
    candidates: list[ReviewCandidate]
    highlighted_candidate_id: str | None
    allocation_target_id: str | None
    allocation: ReviewAllocation | None
    risk: ReviewRisk
    news: ReviewNews
    explanation: ReviewExplanation
    provenance: ReviewProvenance
    usage: ReviewUsage
    orchestration: Literal["langgraph", "sequential"]
