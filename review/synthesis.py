"""Synthesis Agent: approved fact catalog, plan validation, deterministic planning and rendering.

A plan (from the model or from the deterministic resolver) only orders fact IDs
into templates. Python validates it against each template's required fact kinds
and scope, then renders every word from server-owned facts. Warnings,
infeasibility, news coverage, provenance and the disclaimer are attached
regardless of the plan.
"""

from __future__ import annotations

import re
from typing import Any

from agent.explainer import CONCEPTS, REASONS, concept_matches
from agent.profiles import DISCLAIMER
from review.contracts import PLAN_STATUSES, REASON_CODES, TEMPLATES
from review.llm import JsonModel, ModelError, Usage


MAX_BLOCKS = 10
MAX_BLOCK_FACTS = 12
TITLES = {"selection": "Why this portfolio", "holding": "Why this holding and weight",
          "allocation": "How the amounts are calculated", "comparison": "Comparison",
          "risk": "Historical risk", "news": "Recent news context", "coverage": "News coverage",
          "concept": "How it works"}
ALLOWED = {
    "selection": {"selection", "metric", "method"},
    "holding": {"holding", "method", "risk", "metric"},
    "allocation": {"allocation_target", "holding"},
    "comparison": {"comparison"},
    "risk": {"risk", "warning", "metric", "preference_breach", "infeasible"},
    "news": {"news_finding", "holding", "risk"},
    "coverage": {"coverage"},
    "concept": {"concept"},
}
REASON_TEXT = {
    "missing_allocation": "Exact amounts need a budget and a chosen portfolio; add both to see them.",
    "ambiguous_scope": "The question could refer to more than one portfolio or holding.",
    "missing_evidence": "The available facts and news do not cover part of the question.",
    "outside_scope": "Forecasts, live prices and personal trading decisions are outside this review.",
}
UNSUPPORTED_PLAN = {"status": "unsupported", "reason_codes": ["outside_scope"], "blocks": []}
UNSUPPORTED_TEXT = ("This review covers the historical analysis, its candidates and attributed recent reporting. "
                    "It cannot forecast prices or returns, provide live prices, or make personal trading "
                    "decisions, and a general overview would not answer that question.")
LIMITATIONS = ("Limitations: all portfolio figures are historical in-sample estimates from the frozen dataset; "
               "news is reported context that never changes a weight, metric or amount; a lower historical "
               "volatility does not establish whether a portfolio will lose money.")
NEWS_CONTEXT = ("This is reported context. It did not drive the optimizer and does not change any weight or "
                "amount, and it does not establish how the stock will move.")
ALLOCATION_NOTE = ("Each exact target is the budget multiplied by the holding's full-precision weight; display "
                   "amounts are rounded to whole cents separately and reconciled to the total.")


class PlanError(ValueError):
    """Stable validation code for a rejected plan."""


# --------------------------------------------------------------------------
# Catalog
# --------------------------------------------------------------------------

def _entry(fid: str, kind: str, text: str, **scope: Any) -> dict[str, Any]:
    meta = scope.pop("meta", {})
    return {"id": fid, "kind": kind, "scope": {k: v for k, v in scope.items() if v is not None},
            "text": text, "meta": meta}


def _method_text(candidate: dict) -> str:
    prefix = "Illustration only (does not meet your limits): " if candidate["kind"] == "illustration" else ""
    if candidate["frontier_index"] == 0:
        core = (f"{candidate['label']} is frontier point 0, the sampled minimum-variance portfolio: its weights "
                "minimize historical volatility using the sample covariance of the assets.")
    else:
        core = (f"{candidate['label']} is frontier point {candidate['frontier_index']}: its weights minimize "
                f"historical variance at a historical expected return of {candidate['expected_return']:.2%}.")
    return (prefix + core + " All weights are chosen jointly under long-only, fully invested constraints, so no "
            "single weight has a separate documented cause.")


def build_catalog(selection: dict, risk: dict, news: dict, findings: list[dict], interpretation: dict,
                  reference: dict[str, dict[str, str]]) -> dict[str, dict[str, Any]]:
    by_id = {c["id"]: c for c in selection["candidates"]}
    catalog: dict[str, dict[str, Any]] = {}

    def add(entry: dict[str, Any]) -> None:
        if entry["id"] in catalog:
            raise RuntimeError(f"Duplicate fact id {entry['id']}")
        catalog[entry["id"]] = entry

    prefs = selection["preferences"]
    if prefs is not None:
        limit = lambda v: "no limit" if v is None else f"{v:.2%}"  # noqa: E731
        fr = selection["frontier_range"]
        add(_entry("selection.window", "selection",
                   f"Your stated needs: emphasis {prefs['emphasis'].replace('_', ' ')}; maximum annual volatility "
                   f"{limit(prefs['max_volatility'])}; minimum historical expected return "
                   f"{limit(prefs['min_expected_return'])}. The frontier spans {fr['min_volatility']:.2%} to "
                   f"{fr['max_volatility']:.2%} volatility."))
    if selection["status"] == "infeasible":
        add(_entry("selection.infeasible", "infeasible",
                   REASONS[selection["reason"]] + " No portfolio was invented to meet the request; the closest "
                   "sampled point is shown only as an illustration and is not highlighted or allocated."))

    for c in selection["candidates"]:
        key = c["key"]
        if c["kind"] != "illustration":
            text = c["selection"]["description"]
            if c["kind"] == "profile":
                text = f"{c['label']} ({c['key']} profile): {text}"
            if c["highlighted"]:
                text += (f" It is highlighted because it matches your stated emphasis "
                         f"({prefs['emphasis'].replace('_', ' ')}); this is a match to a stated preference over "
                         "historical data, not a suitability judgement.")
            if c["overlaps_with"]:
                text += f" It shares its frontier point with {', '.join(c['overlaps_with'])}."
            add(_entry(f"{key}.selection", "selection", text, candidate=key))
        add(_entry(f"{key}.method", "method", _method_text(c), candidate=key))
        for fact in risk["by_candidate"][c["id"]]:
            add(_entry(fact["id"], fact["kind"], fact["text"], candidate=key, ticker=fact.get("ticker"),
                       sector=fact.get("sector"), metric=fact.get("metric"),
                       meta={"value": fact.get("value"), "label": c["label"]}))
    for fact in risk["comparisons"]:
        keys = [by_id[cid]["key"] for cid in fact["candidates"]]
        add(_entry(fact["id"], "comparison", fact["text"], candidates=keys, metric=fact["metric"]))

    allocation = selection["allocation"]
    if allocation is not None:
        c = by_id[allocation["candidate_id"]]
        cur, amount = allocation["currency"], allocation["amount"]
        for ticker, weight in allocation["weights"].items():
            if f"{c['key']}.{ticker.lower()}.weight" not in catalog:
                continue
            add(_entry(f"{c['key']}.{ticker.lower()}.target", "allocation_target",
                       f"For your {amount} {cur} budget in {c['label']}, {ticker}'s exact target is "
                       f"{allocation['target_amounts'][ticker]} {cur}: the budget multiplied by its "
                       f"{weight:.2%} target weight. The rounded display amount is "
                       f"{allocation['display']['amounts'].get(ticker, '0.00')} {cur}.",
                       candidate=c["key"], ticker=ticker))

    add(_entry("coverage.overall", "coverage", coverage_text(news)))
    if news["status"] != "not_requested":
        for row in news["coverage"]:
            text = (f"{row['ticker']}: {row['article_count']} recent item(s), latest published "
                    f"{row['latest_published_at']}." if row["article_count"]
                    else f"{row['ticker']}: no recent items in the window. Empty coverage does not imply safety.")
            add(_entry(f"coverage.{row['ticker'].lower()}", "coverage", text, ticker=row["ticker"]))
        add(_entry("coverage.interpretation", "coverage", interpretation_text(interpretation)))
    for finding in findings:
        add(_entry(finding["id"], "news_finding", finding_text(finding), ticker=finding["ticker"],
                   meta={"monitor": finding["monitor"]}))
    for cid, text in CONCEPTS.items():
        add(_entry(cid, "concept", text))
    return catalog


def coverage_text(news: dict) -> str:
    status = news["status"]
    if status == "not_requested":
        return ("News was not requested for this review, so no recent reporting was retrieved. Turn on news "
                "to see attributed recent articles.")
    if status == "no_eligible_holdings":
        return "News: no displayed portfolio has a material holding to research."
    if status == "unavailable":
        return (f"News is unavailable ({news['reason']}). Portfolio selection and historical risk are unaffected; "
                "empty coverage does not imply safety.")
    label = news["freshness_label"] or "Recent news"
    window = f"{news['window_start']} to {news['window_end']}"
    delay = ("publication delay not confirmed by the provider" if news["confirmed_delay_minutes"] is None
             else f"confirmed feed delay {news['confirmed_delay_minutes']} minutes")
    if status == "no_recent_items":
        return (f"{label} from {news['provider']} (retrieved {news['retrieved_at']}, window {window}, {delay}): no "
                f"recent items for {', '.join(news['eligible_tickers'])}. Empty coverage can reflect limited "
                "provider coverage and does not imply safety.")
    return (f"{label} from {news['provider']} (retrieved {news['retrieved_at']}, window {window}, {delay}): "
            f"{len(news['articles'])} attributed article(s) across {', '.join(news['eligible_tickers'])}.")


def interpretation_text(interpretation: dict) -> str:
    mode = interpretation["mode"]
    if mode == "llm":
        return f"AI interpretation: {interpretation['accepted']} finding(s) passed source and span validation."
    if mode == "failed":
        return (f"AI interpretation failed ({interpretation['reason']}); the attributed articles are listed "
                "without interpretation.")
    if mode == "not_requested":
        return "AI interpretation was not requested; the attributed articles are listed without interpretation."
    return "AI interpretation: not applicable (no articles to interpret)."


def finding_text(finding: dict) -> str:
    def account(ev: dict) -> str:
        return f"{ev['source']} reported on {ev['published_at'][:10]}: \"{ev['span']}\""

    if finding["evidence_status"] == "conflicting":
        return (f"{finding['ticker']} ({finding['event_label']}), conflicting reports: "
                + "; ".join(account(e) for e in finding["evidence"])
                + ". The accounts disagree, so this is not presented as a single fact.")
    return (f"{finding['ticker']} ({finding['event_label']}): "
            + "; ".join(account(e) for e in finding["evidence"]) + ".")


def model_catalog(catalog: dict[str, dict]) -> list[dict[str, Any]]:
    return [{"id": e["id"], "kind": e["kind"], "scope": e["scope"], "text": e["text"]} for e in catalog.values()]


# --------------------------------------------------------------------------
# Plan validation
# --------------------------------------------------------------------------

def plan_schema(catalog: dict[str, dict]) -> dict[str, Any]:
    block = {"type": "object", "additionalProperties": False, "required": ["template", "fact_ids"],
             "properties": {"template": {"type": "string", "enum": list(TEMPLATES)},
                            "fact_ids": {"type": "array", "items": {"type": "string", "enum": list(catalog)}}}}
    return {"type": "object", "additionalProperties": False, "required": ["status", "reason_codes", "blocks"],
            "properties": {"status": {"type": "string", "enum": list(PLAN_STATUSES)},
                           "reason_codes": {"type": "array", "items": {"type": "string", "enum": list(REASON_CODES)}},
                           "blocks": {"type": "array", "items": block}}}


def validate_block(block: Any, catalog: dict[str, dict]) -> dict[str, Any]:
    if not isinstance(block, dict) or set(block) != {"template", "fact_ids"}:
        raise PlanError("invalid_block_shape")
    template, ids = block["template"], block["fact_ids"]
    if template not in TEMPLATES:
        raise PlanError("unknown_template")
    if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_BLOCK_FACTS:
        raise PlanError("invalid_block_fact_count")
    if any(not isinstance(i, str) or i not in catalog for i in ids):
        raise PlanError("unknown_fact")
    if len(set(ids)) != len(ids):
        raise PlanError("duplicate_fact")
    facts = [catalog[i] for i in ids]
    kinds = [f["kind"] for f in facts]
    if any(k not in ALLOWED[template] for k in kinds):
        raise PlanError("fact_kind_not_allowed")
    scoped = {f["scope"]["candidate"] for f in facts if "candidate" in f["scope"]}
    if template != "comparison" and len(scoped) > 1:
        raise PlanError("cross_candidate_block")

    def need(kind: str) -> list[dict]:
        found = [f for f in facts if f["kind"] == kind]
        if not found:
            raise PlanError(f"missing_{kind}")
        return found

    if template == "selection":
        if not any(f["kind"] == "selection" and "candidate" in f["scope"] for f in facts):
            raise PlanError("missing_selection")
    elif template == "holding":
        need("holding")
        need("method")
        held = {f["scope"]["ticker"] for f in facts if f["kind"] == "holding"}
        if any(f["kind"] == "risk" and f["scope"].get("ticker") not in (None, *held) for f in facts):
            raise PlanError("cross_ticker_block")
    elif template == "allocation":
        targets = {f["scope"]["ticker"] for f in need("allocation_target")}
        if any(f["kind"] == "holding" and f["scope"]["ticker"] not in targets for f in facts):
            raise PlanError("cross_ticker_block")
    elif template == "comparison":
        need("comparison")
    elif template == "risk":
        if not any(k in ("risk", "warning", "preference_breach", "infeasible") for k in kinds):
            raise PlanError("missing_risk")
    elif template == "news":
        news_tickers = {f["scope"]["ticker"] for f in need("news_finding")}
        held = {f["scope"]["ticker"] for f in need("holding")}
        if not news_tickers <= held or not held <= news_tickers:
            raise PlanError("cross_ticker_block")
        if any(f["kind"] == "risk" and f["scope"].get("ticker") not in news_tickers for f in facts):
            raise PlanError("cross_ticker_block")
    return {"template": template, "fact_ids": list(ids)}


def validate_plan(plan: Any, catalog: dict[str, dict], *, has_question: bool, fallback: bool = False
                  ) -> dict[str, Any]:
    if not isinstance(plan, dict) or set(plan) != {"status", "reason_codes", "blocks"}:
        raise PlanError("invalid_plan_shape")
    status, reasons, blocks = plan["status"], plan["reason_codes"], plan["blocks"]
    if status not in PLAN_STATUSES:
        raise PlanError("invalid_status")
    if (not isinstance(reasons, list) or any(r not in REASON_CODES for r in reasons)
            or len(set(reasons)) != len(reasons)):
        raise PlanError("invalid_reason_codes")
    if not isinstance(blocks, list) or len(blocks) > MAX_BLOCKS:
        raise PlanError("invalid_block_count")
    if status == "overview":
        if (has_question and not fallback) or reasons or not blocks:
            raise PlanError("invalid_overview")
    else:
        if not has_question:
            raise PlanError("status_requires_question")
        if status == "answered" and (reasons or not blocks):
            raise PlanError("invalid_answered")
        if status == "partial" and (not reasons or not blocks):
            raise PlanError("invalid_partial")
        if status in ("clarification_required", "unsupported") and (not reasons or blocks):
            raise PlanError(f"invalid_{status}")
    return {"status": status, "reason_codes": list(reasons),
            "blocks": [validate_block(b, catalog) for b in blocks]}


# --------------------------------------------------------------------------
# Deterministic planning (AI off, and the labelled fallback overview)
# --------------------------------------------------------------------------

FORECAST = re.compile(
    r"\b(will|would|going to|gonna)\b[^?.]*\b(rise|fall|go up|go down|increase|decrease|drop|gain|grow|"
    r"outperform|underperform|crash|rally|recover|move)\b|\bnext (day|week|month|quarter|year)\b|\bforecast|"
    r"\bpredict|\bprice target|\bshould i (buy|sell|invest)|\b(live|current|today'?s) price|\bright now\b|"
    r"\btomorrow\b|\bguarantee", re.I)
INTENTS = {
    "allocation": re.compile(r"how much|\bamount|allocat|\bmoney\b|\bdollars?\b|\brupees?\b|\bbudget\b|\bcash\b", re.I),
    "comparison": re.compile(r"less volatile|more volatile|riskier|less risky|more risky|\bcompar|\bversus\b|\bvs\.?\b|"
                             r"difference between|higher return|lower return|\bwhich (one|portfolio|option|profile)? ?(is|has)\b|"
                             r"\b(look|looks|seem|seems|are|is) (the same|similar|identical|alike)\b|\bdiffer(s|ent|ence)?\b", re.I),
    "news": re.compile(r"\bnews\b|\breport|\bheadline|\barticle|\bannounce|\bevent\b|\bhappen", re.I),
    "risk": re.compile(r"\brisk|volatil|concentrat|diversif|\bsector|\bexposure", re.I),
    "holding": re.compile(r"\bwhy\b|\binclud|\bhold|\bweight|so much|so little", re.I),
    "concept": re.compile(r"what is|what are|what does|\bmean|how does|how do|\bexplain|\bdefin", re.I),
}


def forecast_only(question: str | None) -> bool:
    """A forecast, live-price or trading request with nothing else answerable in it."""
    if question is None or not FORECAST.search(question):
        return False
    return not {name for name, pattern in INTENTS.items() if pattern.search(question)} - {"concept"}


def mentioned_tickers(question: str, assets: list[str], reference: dict[str, dict[str, str]]) -> list[str]:
    from review.classify import discusses
    return [t for t in assets if discusses(question, t, reference)]


def mentioned_candidates(question: str, candidates: list[dict]) -> list[dict]:
    """Labels match on their own; bare "low"/"medium"/"high" only as "<name> profile",
    so "low volatility" is never read as a reference to a portfolio."""
    lowered = question.casefold()
    found = []
    for c in candidates:
        if c["kind"] == "illustration":
            words = {"closest", "illustration"}
        else:
            words = {c["label"].casefold()}
            if c["kind"] == "profile":
                words.add(f"{c['key']} profile")
        if any(re.search(rf"\b{re.escape(w)}\b", lowered) for w in words):
            found.append(c)
    return found


def overview_plan(selection: dict, catalog: dict[str, dict], findings: list[dict], news: dict) -> dict[str, Any]:
    blocks = []
    shown = [c for c in selection["candidates"] if c["kind"] != "illustration"]
    for c in shown:
        k = c["key"]
        blocks.append({"template": "selection", "fact_ids": [f"{k}.selection", f"{k}.expected_return",
                                                            f"{k}.sharpe_ratio"]})
        blocks.append({"template": "risk", "fact_ids": [f"{k}.volatility", f"{k}.concentration",
                                                       f"{k}.diversification"]})
    vols = [fid for fid, f in catalog.items() if f["kind"] == "comparison" and f["scope"]["metric"] == "volatility"]
    if vols:
        blocks.append({"template": "comparison", "fact_ids": vols[:MAX_BLOCK_FACTS]})
    for c in selection["candidates"]:
        if c["kind"] == "illustration":
            k = c["key"]
            ids = ["selection.infeasible", f"{k}.volatility", f"{k}.expected_return"] + [
                fid for fid, f in catalog.items() if f["kind"] == "preference_breach"]
            blocks.append({"template": "risk", "fact_ids": ids[:MAX_BLOCK_FACTS]})
    if selection["allocation"] is not None:
        targets = [fid for fid, f in catalog.items() if f["kind"] == "allocation_target"]
        if targets:
            blocks.append({"template": "allocation", "fact_ids": targets[:MAX_BLOCK_FACTS]})
    for finding in findings[:2]:
        holder = _holder(finding["ticker"], selection, catalog)
        if holder:
            blocks.append({"template": "news", "fact_ids": [finding["id"], holder]})
    if news["status"] != "not_requested" and len(blocks) < MAX_BLOCKS:
        blocks.append({"template": "coverage", "fact_ids": ["coverage.overall"]})
    return {"status": "overview", "reason_codes": [], "blocks": blocks[:MAX_BLOCKS]}


def _holder(ticker: str, selection: dict, catalog: dict[str, dict], preferred: dict | None = None) -> str | None:
    order = ([preferred] if preferred else []) + [c for c in selection["candidates"] if c["kind"] != "illustration"]
    for c in order:
        fid = f"{c['key']}.{ticker.lower()}.weight"
        if fid in catalog:
            return fid
    return None


def deterministic_plan(question: str | None, selection: dict, catalog: dict[str, dict], findings: list[dict],
                       news: dict, reference: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Keyword routing over server-owned facts. Conservative: unclear scope asks for clarification."""
    if question is None:
        return overview_plan(selection, catalog, findings, news)
    assets = selection["metadata"]["assets"]
    q = question.casefold()
    forecast = bool(FORECAST.search(question))
    tickers = mentioned_tickers(question, assets, reference)
    cands = selection["candidates"]
    shown = [c for c in cands if c["kind"] != "illustration"]
    refs = mentioned_candidates(question, cands)
    intents = {name for name, pattern in INTENTS.items() if pattern.search(question)}
    by_id = {c["id"]: c for c in cands}
    alloc_c = by_id.get(selection["allocation_target_id"]) if selection["allocation_target_id"] else None
    highlighted = by_id.get(selection["highlighted_candidate_id"]) if selection["highlighted_candidate_id"] else None
    blocks: list[dict] = []
    reasons: list[str] = []

    def resolve(ticker: str | None = None) -> dict | None:
        if len(refs) == 1:
            return refs[0]
        if len(refs) > 1:
            return None
        for c in (alloc_c, highlighted):
            if c is not None:
                return c
        if len(shown) == 1:
            return shown[0]
        if not shown:
            return next((c for c in cands if c["kind"] == "illustration"), None)
        if ticker:
            holders = [c for c in shown if f"{c['key']}.{ticker.lower()}.weight" in catalog]
            if len(holders) == 1:
                return holders[0]
        return None

    def add_reason(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    if forecast_only(question):
        return dict(UNSUPPORTED_PLAN, reason_codes=["outside_scope"])

    if "concept" in intents:
        concepts = concept_matches(question, catalog)
        if concepts:
            blocks.append({"template": "concept", "fact_ids": concepts})

    if "comparison" in intents:
        group = refs if len(refs) >= 2 else shown
        metric = ("sharpe_ratio" if "sharpe" in q else "expected_return" if "return" in q else "volatility")
        keys = {c["key"] for c in group}
        ids = [fid for fid, f in catalog.items() if f["kind"] == "comparison" and f["scope"]["metric"] == metric
               and set(f["scope"]["candidates"]) <= keys]
        if ids:
            blocks.append({"template": "comparison", "fact_ids": ids[:MAX_BLOCK_FACTS]})
        else:
            add_reason("missing_evidence")

    needs_candidate = intents & {"allocation", "holding", "risk", "news"} or tickers
    candidate = resolve(tickers[0] if tickers else None) if needs_candidate else None
    if needs_candidate and candidate is None and "comparison" not in intents:
        if len(shown) > 1 and not (intents & {"news"} and not ({"holding", "allocation", "risk"} & intents)):
            return {"status": "clarification_required", "reason_codes": ["ambiguous_scope"], "blocks": []}

    if candidate is not None and candidate["kind"] == "illustration" and candidate not in refs and not tickers:
        ids = ["selection.infeasible"] + [fid for fid, f in catalog.items() if f["kind"] == "preference_breach"]
        blocks.append({"template": "risk", "fact_ids": (ids + [f"{candidate['key']}.volatility"])[:MAX_BLOCK_FACTS]})
        candidate = None

    if candidate is not None:
        k = candidate["key"]
        focus = tickers or ([max(candidate["weights"], key=candidate["weights"].get)]
                            if intents & {"holding", "allocation"} and re.search(r"so much|largest|biggest", q) else [])
        if "holding" in intents or (tickers and not intents & {"allocation", "news", "risk", "comparison"}):
            for t in focus[:3]:
                weight = f"{k}.{t.lower()}.weight"
                if weight in catalog:
                    blocks.append({"template": "holding", "fact_ids": [weight, f"{k}.method",
                                                                        f"{k}.{t.lower()}.risk_share"]})
                else:
                    blocks.append({"template": "risk", "fact_ids": [f"{k}.diversification"]})
                    add_reason("missing_evidence")
            if not focus:
                blocks.append({"template": "selection", "fact_ids": [f"{k}.selection"]}
                              if f"{k}.selection" in catalog else {"template": "risk", "fact_ids": [f"{k}.volatility"]})
        if "allocation" in intents:
            if alloc_c is not None and alloc_c["key"] == k:
                ids = ([f"{k}.{t.lower()}.target" for t in focus if f"{k}.{t.lower()}.target" in catalog]
                       or [fid for fid, f in catalog.items() if f["kind"] == "allocation_target"])
                if ids:
                    blocks.append({"template": "allocation", "fact_ids": ids[:MAX_BLOCK_FACTS]})
                else:
                    add_reason("missing_evidence")
            else:
                add_reason("missing_allocation")
                if not any(b["template"] == "holding" for b in blocks):
                    for t in focus[:3]:
                        if f"{k}.{t.lower()}.weight" in catalog:
                            blocks.append({"template": "holding",
                                           "fact_ids": [f"{k}.{t.lower()}.weight", f"{k}.method"]})
        if "risk" in intents:
            ids = [f"{k}.volatility", f"{k}.concentration", f"{k}.diversification"]
            ids += [f"{k}.{t.lower()}.risk_share" for t in tickers if f"{k}.{t.lower()}.risk_share" in catalog]
            ids += [fid for fid, f in catalog.items() if f["kind"] in ("preference_breach",)
                    and f["scope"].get("candidate") == k]
            blocks.append({"template": "risk", "fact_ids": ids[:MAX_BLOCK_FACTS]})

    if "news" in intents:
        wanted = [f for f in findings if not tickers or f["ticker"] in tickers]
        added = False
        for finding in wanted[:3]:
            holder = _holder(finding["ticker"], selection, catalog, candidate)
            if holder:
                blocks.append({"template": "news", "fact_ids": [finding["id"], holder]})
                added = True
        cov = ["coverage.overall"] if "coverage.overall" in catalog else []
        cov += [f"coverage.{t.lower()}" for t in tickers if f"coverage.{t.lower()}" in catalog]
        if cov:
            blocks.append({"template": "coverage", "fact_ids": cov})
        if not added:
            add_reason("missing_evidence")

    if forecast:
        add_reason("outside_scope")
    blocks = _dedupe_blocks(blocks)[:MAX_BLOCKS]
    if forecast and not [b for b in blocks if b["template"] != "concept"]:
        return {"status": "unsupported", "reason_codes": ["outside_scope"], "blocks": []}
    if not blocks:
        return {"status": "unsupported", "reason_codes": reasons or ["missing_evidence"], "blocks": []}
    return {"status": "partial" if reasons else "answered", "reason_codes": reasons, "blocks": blocks}


def _dedupe_blocks(blocks: list[dict]) -> list[dict]:
    seen, out = set(), []
    for b in blocks:
        key = (b["template"], tuple(b["fact_ids"]))
        if key not in seen:
            seen.add(key)
            out.append({"template": b["template"], "fact_ids": list(dict.fromkeys(b["fact_ids"]))})
    return out


# --------------------------------------------------------------------------
# Model planning
# --------------------------------------------------------------------------

def model_plan(model: JsonModel, question: str | None, selection: dict, catalog: dict[str, dict], news: dict,
               interpretation: dict, *, timeout: float, usage: Usage) -> Any:
    by_id = {c["id"]: c for c in selection["candidates"]}
    inputs = {
        "question": question,
        "selections": {
            "candidate_status": selection["status"],
            "candidates": [{"key": c["key"], "label": c["label"], "kind": c["kind"],
                            "highlighted": c["highlighted"], "frontier_index": c["frontier_index"]}
                           for c in selection["candidates"]],
            "highlighted": by_id[selection["highlighted_candidate_id"]]["key"]
            if selection["highlighted_candidate_id"] else None,
            "allocation_candidate": by_id[selection["allocation_target_id"]]["key"]
            if selection["allocation_target_id"] else None,
            "budget_supplied": selection["allocation"] is not None,
            "news_status": news["status"], "news_interpretation": interpretation["mode"],
        },
        "facts": model_catalog(catalog),
    }
    return model.complete("synthesis", inputs, plan_schema(catalog), timeout=timeout, usage=usage)


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def _block_text(block: dict, catalog: dict[str, dict]) -> str:
    facts = [catalog[i] for i in block["fact_ids"]]
    parts = [f["text"] for f in facts]
    if block["template"] == "allocation":
        parts.append(ALLOCATION_NOTE)
    if block["template"] == "news":
        for f in facts:
            if f["kind"] != "news_finding":
                continue
            holding = next(h for h in facts if h["kind"] == "holding" and h["scope"]["ticker"] == f["scope"]["ticker"])
            parts.append(f"{f['meta']['monitor'][0].upper() + f['meta']['monitor'][1:]} are worth monitoring because "
                         f"{holding['meta']['label']} has a {holding['meta']['value']:.2%} target weight in "
                         f"{f['scope']['ticker']}.")
        parts.append(NEWS_CONTEXT)
    return " ".join(parts)


def mandatory_ids(plan: dict, selection: dict, catalog: dict[str, dict]) -> list[str]:
    discussed: set[str] = set()
    for block in plan["blocks"]:
        for fid in block["fact_ids"]:
            scope = catalog[fid]["scope"]
            if "candidate" in scope:
                discussed.add(scope["candidate"])
            discussed.update(scope.get("candidates", []))
    if plan["status"] == "overview":
        discussed = {c["key"] for c in selection["candidates"]}
    elif plan["status"] == "clarification_required":
        # The reader is asked to choose among these options, so each one's warnings stay visible.
        discussed |= {c["key"] for c in selection["candidates"] if c["kind"] != "illustration"}
    ids = [fid for fid, f in catalog.items() if f["kind"] == "infeasible" or f["kind"] == "preference_breach"]
    ids += [fid for fid, f in catalog.items() if f["kind"] == "warning" and f["scope"]["candidate"] in discussed]
    ids += [fid for fid in ("selection.window", "coverage.interpretation") if fid in catalog]
    if catalog.get("coverage.interpretation"):
        ids.append("coverage.overall")
    return list(dict.fromkeys(ids))


def provenance_text(metadata: dict, snapshot: str) -> str:
    c = metadata["constraints"]
    return (f"Dataset: {metadata['start_date']} to {metadata['end_date']} (snapshot {snapshot}); "
            f"{metadata['trading_days']} trading days per year; annual risk-free rate "
            f"{metadata['risk_free_rate']:.2%}. Constraints: fully invested={c['fully_invested']}, "
            f"long-only={c['long_only']}, leverage allowed={c['leverage_allowed']}.")


def render(plan: dict, selection: dict, catalog: dict[str, dict], *, label: str | None = None) -> dict[str, Any]:
    blocks = [{"template": b["template"], "title": TITLES[b["template"]], "fact_ids": list(b["fact_ids"]),
               "text": _block_text(b, catalog)} for b in plan["blocks"]]
    notices = []
    if label:
        notices.append(label)
    if plan["status"] == "unsupported":
        notices.append(UNSUPPORTED_TEXT)
    if plan["status"] == "clarification_required":
        options = ", ".join(c["label"] for c in selection["candidates"] if c["kind"] != "illustration")
        notices.append(f"Which portfolio do you mean? Options: {options}. Ask again naming one of them.")
    for code in plan["reason_codes"]:
        if not (plan["status"] == "unsupported" and code == "outside_scope"):
            notices.append(REASON_TEXT[code])
    mandatory = mandatory_ids(plan, selection, catalog)
    cited = {fid for b in blocks for fid in b["fact_ids"]}
    paragraphs = notices + [f"{b['title']}: {b['text']}" for b in blocks] + [
        catalog[i]["text"] for i in mandatory if i not in cited]  # each mandatory fact appears exactly once
    provenance = provenance_text(selection["metadata"], selection["snapshot_id"])
    paragraphs += [provenance, LIMITATIONS, DISCLAIMER]
    return {"status": plan["status"], "reason_codes": list(plan["reason_codes"]), "blocks": blocks,
            "notices": notices, "mandatory_fact_ids": mandatory,
            "mandatory": [{"id": i, "text": catalog[i]["text"]} for i in mandatory],
            "provenance": provenance, "limitations": LIMITATIONS, "disclaimer": DISCLAIMER,
            "text": "\n\n".join(paragraphs)}


def synthesize(question: str | None, selection: dict, catalog: dict[str, dict], findings: list[dict], news: dict,
               interpretation: dict, reference: dict[str, dict[str, str]], *, use_llm: bool,
               model: JsonModel | None, timeout: float, usage: Usage, model_error: str | None = None
               ) -> dict[str, Any]:
    """Return {plan, mode, fallback_reason}. Every path ends in a validated plan."""
    has_question = question is not None
    if not use_llm:
        plan = validate_plan(deterministic_plan(question, selection, catalog, findings, news, reference),
                             catalog, has_question=has_question)
        return {"plan": plan, "mode": "deterministic", "fallback_reason": None}
    if forecast_only(question):
        # Decided in Python: no model call can turn a forecast request into a supported answer.
        plan = validate_plan(dict(UNSUPPORTED_PLAN, reason_codes=["outside_scope"]), catalog, has_question=True)
        return {"plan": plan, "mode": "deterministic", "fallback_reason": None}
    reason = model_error
    if model is not None and reason is None:
        try:
            raw = model_plan(model, question, selection, catalog, news, interpretation, timeout=timeout,
                             usage=usage)
            plan = validate_plan(raw, catalog, has_question=has_question)
            if (has_question and FORECAST.search(question)
                    and (plan["status"] == "answered" or "outside_scope" not in plan["reason_codes"])):
                raise PlanError("forecast_not_flagged")
            return {"plan": plan, "mode": "llm", "fallback_reason": None}
        except PlanError as error:
            reason = f"invalid_plan:{error}"
        except ModelError as error:
            reason = str(error)
        except Exception:
            reason = "synthesis_failed"
    plan = validate_plan(overview_plan(selection, catalog, findings, news), catalog, has_question=has_question,
                         fallback=True)
    return {"plan": plan, "mode": "fallback", "fallback_reason": reason or "model_unavailable"}
