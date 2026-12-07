from fastapi import APIRouter, Depends, Request

from agent.preferences import Preferences
from api.deps import get_payload, get_state
from api.errors import domain_errors
from api.sanitize import public
from api.schemas.common import ERROR_RESPONSES, ErrorResponse
from api.schemas.review import PortfolioReviewRequest, PortfolioReviewResponse
from api.state import AnalysisState
from review.contracts import ReviewRequest
from review.graph import run_review


router = APIRouter(tags=["review"], responses={**ERROR_RESPONSES, 429: {"model": ErrorResponse}})


@router.post("/portfolio-review", response_model=PortfolioReviewResponse)
def portfolio_review(body: PortfolioReviewRequest, request: Request, payload: dict = Depends(get_payload),
                     state: AnalysisState = Depends(get_state)):
    """Multi-agent review: candidates, historical risk, attributed recent news and a validated explanation.

    Offline and deterministic unless include_news / use_llm are set. News and
    model failures return 200 with their own status codes; baseline and
    allocation validation errors return 422. Declared sync so the threadpool
    absorbs slow provider calls.
    """
    if body.use_llm:
        request.app.state.review_llm_limiter.check(request)
    if body.include_news:
        request.app.state.news_limiter.check(request)
    runtime = request.app.state.review
    with domain_errors():
        preferences = Preferences(**body.preferences.model_dump()) if body.preferences else None
        review_request = ReviewRequest(preferences=preferences, allocation_target=body.allocation_target,
                                       amount=body.amount, currency=body.currency, question=body.question,
                                       include_news=body.include_news, use_llm=body.use_llm)
        result = run_review(review_request, payload, reference=state.reference,
                            news_provider=runtime.news_provider, model_factory=runtime.model_factory,
                            now=runtime.now, deadline=runtime.deadline, news_window=runtime.news_window)
    return public(result)
