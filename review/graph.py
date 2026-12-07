"""LangGraph StateGraph for the multi-agent portfolio review.

    load -> select -> (risk || news) -> synthesize -> validate

Risk and news run in parallel and write separate state keys; synthesis waits
for both through a single multi-source edge. Clock, news provider and model
clients are runtime dependencies held in this closure, never in state. Without
LangGraph installed the same nodes run sequentially in the same order.
"""

from __future__ import annotations

import json
import time
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, TypedDict

from agent.cache import load_analysis
from analytics.reference import load_reference
from review.classify import classify
from review.contracts import ReviewRequest
from review.llm import ChatGroqJsonModel, JsonModel, ModelError, Usage
from review.news import DEFAULT_WINDOW, ReviewNewsProvider, iso, research
from review.risk import assess_risk
from review.selection import select_candidates
from review.synthesis import build_catalog, render, synthesize, validate_plan


DEFAULT_DEADLINE = 60.0
FALLBACK_LABEL = ("General overview: the AI plan was unavailable or failed validation, so this is not an answer "
                  "to the question.")


class ReviewState(TypedDict, total=False):
    payload: dict
    reference: dict
    selection: dict
    risk: dict
    news: dict
    findings: list
    interpretation: dict
    catalog: dict
    synthesis: dict
    result: dict


def _langgraph():
    try:
        from langgraph.graph import END, START, StateGraph
        return StateGraph, START, END
    except ImportError:
        return None


def run_review(request: ReviewRequest, payload: dict | None = None, *, reference: dict | None = None,
               news_provider: ReviewNewsProvider | None = None, model: JsonModel | None = None,
               model_factory: Callable[[], JsonModel] | None = None,
               now: Callable[[], datetime] | None = None, monotonic: Callable[[], float] = time.monotonic,
               deadline: float = DEFAULT_DEADLINE, news_window: timedelta = DEFAULT_WINDOW) -> dict[str, Any]:
    """Run one review. Baseline and allocation validation errors propagate (ValueError);
    news and model failures degrade only their own sections."""
    clock = now or (lambda: datetime.now(timezone.utc))
    as_of = clock()
    started = monotonic()
    usage = Usage()
    runtime: dict[str, Any] = {"model": model, "model_error": None, "owned": False}
    if request.use_llm and model is None:
        try:
            runtime["model"] = (model_factory or ChatGroqJsonModel.from_environment)()
            runtime["owned"] = True
        except ModelError as error:
            runtime["model_error"] = str(error)
        except Exception:
            runtime["model_error"] = "model_unavailable"

    def remaining() -> float:
        return max(0.0, deadline - (monotonic() - started))

    def load_node(state):
        data = deepcopy(payload) if payload is not None else load_analysis()
        return {"payload": data, "reference": reference or load_reference(data["metadata"]["assets"])}

    def select_node(state):
        return {"selection": select_candidates(state["payload"], request)}

    def risk_node(state):
        return {"risk": assess_risk(state["selection"], state["payload"], state["reference"])}

    def news_node(state):
        news = research(news_provider, include_news=request.include_news,
                        candidates=state["selection"]["candidates"],
                        assets=state["payload"]["metadata"]["assets"], now=as_of, window=news_window)
        model_for_news = runtime["model"] if runtime["model_error"] is None else None
        findings, interpretation = classify(news, use_llm=request.use_llm, model=model_for_news,
                                            reference=state["reference"], timeout=remaining(), usage=usage)
        if request.use_llm and runtime["model_error"] and news["status"] == "available":
            interpretation = {**interpretation, "mode": "failed", "reason": runtime["model_error"]}
        return {"news": news, "findings": findings, "interpretation": interpretation}

    def synthesize_node(state):
        catalog = build_catalog(state["selection"], state["risk"], state["news"], state["findings"],
                                state["interpretation"], state["reference"])
        outcome = synthesize(request.question, state["selection"], catalog, state["findings"], state["news"],
                             state["interpretation"], state["reference"], use_llm=request.use_llm,
                             model=runtime["model"], timeout=remaining(), usage=usage,
                             model_error=runtime["model_error"])
        return {"catalog": catalog, "synthesis": outcome}

    def validate_node(state):
        return {"result": _validate_and_assemble(state, request, as_of, usage, runtime, started, monotonic)}

    nodes = [("load", load_node), ("select", select_node), ("risk", risk_node), ("news", news_node),
             ("synthesize", synthesize_node), ("validate", validate_node)]
    graph_api = _langgraph()
    try:
        if graph_api is None:
            state: dict = {}
            for _, node in nodes:
                state.update(node(state))
        else:
            StateGraph, START, END = graph_api
            builder = StateGraph(ReviewState)
            for name, node in nodes:
                builder.add_node(name, node)
            builder.add_edge(START, "load")
            builder.add_edge("load", "select")
            builder.add_edge("select", "risk")
            builder.add_edge("select", "news")
            builder.add_edge(["risk", "news"], "synthesize")
            builder.add_edge("synthesize", "validate")
            builder.add_edge("validate", END)
            state = builder.compile().invoke({})
    finally:
        if runtime["owned"] and runtime["model"] is not None:
            try:
                runtime["model"].close()
            except Exception:
                pass
    result = state["result"]
    result["orchestration"] = "langgraph" if graph_api else "sequential"
    return result


def _validate_and_assemble(state: dict, request: ReviewRequest, as_of: datetime, usage: Usage, runtime: dict,
                           started: float, monotonic: Callable[[], float]) -> dict[str, Any]:
    """Deterministic gate: an LLM never decides whether its own output is valid."""
    selection, catalog, outcome = state["selection"], state["catalog"], state["synthesis"]
    has_question = request.question is not None
    plan = validate_plan(outcome["plan"], catalog, has_question=has_question,
                         fallback=outcome["mode"] == "fallback")
    label = FALLBACK_LABEL if outcome["mode"] == "fallback" and has_question else None
    explanation = render(plan, selection, catalog, label=label)
    if render(plan, selection, catalog, label=label) != explanation:
        raise RuntimeError("Rendering is not deterministic.")
    for fid in explanation["mandatory_fact_ids"]:
        if catalog[fid]["text"] not in explanation["text"]:
            raise RuntimeError("A mandatory fact is missing from the rendered review.")
    for required in (explanation["provenance"], explanation["disclaimer"]):
        if required not in explanation["text"]:
            raise RuntimeError("Provenance or disclaimer missing from the rendered review.")

    # Financial integrity: candidates and allocation must equal a fresh deterministic selection.
    fresh = select_candidates(state["payload"], request)
    if fresh["candidates"] != selection["candidates"] or fresh["allocation"] != selection["allocation"]:
        raise RuntimeError("Candidate weights, metrics or allocation changed during the review.")

    news = state["news"]
    public_news = {key: value for key, value in news.items() if not key.startswith("_")}
    public_news.update(findings=state["findings"], interpretation=state["interpretation"])
    explanation.update(
        mode=outcome["mode"], fallback_reason=outcome["fallback_reason"], question=request.question,
        question_answered=bool(has_question and outcome["mode"] in ("llm", "deterministic")
                               and plan["status"] == "answered"),
        model=getattr(runtime["model"], "model", None) if request.use_llm else None)
    result = {
        "status": selection["status"], "reason": selection["reason"], "rule": selection["rule"],
        "preferences": selection["preferences"], "frontier_range": selection["frontier_range"],
        "window": selection["window"], "candidates": selection["candidates"],
        "highlighted_candidate_id": selection["highlighted_candidate_id"],
        "allocation_target_id": selection["allocation_target_id"], "allocation": selection["allocation"],
        "risk": state["risk"], "news": public_news, "explanation": explanation,
        "provenance": {"metadata": selection["metadata"], "snapshot_id": selection["snapshot_id"],
                       "as_of": iso(as_of), "selection_inputs": selection["selection_inputs"],
                       "disclaimer": selection["disclaimer"]},
        "usage": {**usage.to_dict(), "latency_ms": round((monotonic() - started) * 1000, 1)},
    }
    json.dumps(result, allow_nan=False)  # must be JSON-serializable without NaN
    return result
