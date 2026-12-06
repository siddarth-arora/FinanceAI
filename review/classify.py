"""News classification stage: one optional model call, then strict Python validation."""

from __future__ import annotations

import re
from typing import Any

from review.contracts import EVENTS, EVIDENCE_STATUSES
from review.llm import JsonModel, ModelError, Usage
from review.news import NewsRecord


MAX_FINDINGS = 20
MAX_EVIDENCE = 4
MIN_SPAN, MAX_SPAN = 3, 300
# Common names the static reference does not spell out. Display/relevance only.
EXTRA_ALIASES = {"GOOGL": ("Google",), "META": ("Facebook",), "JNJ": ("J&J",), "PG": ("P&G",),
                 "XOM": ("ExxonMobil",), "JPM": ("JPMorgan",)}
_SUFFIXES = re.compile(r"\b(inc|corporation|corp|company|co|plc|ltd|class a|class b)\b\.?", re.I)
MONITOR = {
    "earnings_or_guidance": "subsequent results and any revised guidance",
    "product_or_operations": "updated timelines or operational disclosures",
    "regulation_or_litigation": "regulatory or court developments",
    "financing_or_balance_sheet": "financing terms and balance-sheet disclosures",
    "other_material_event": "follow-up reporting on this event",
}
EVENT_LABELS = {
    "earnings_or_guidance": "earnings or guidance", "product_or_operations": "product or operations",
    "regulation_or_litigation": "regulation or litigation",
    "financing_or_balance_sheet": "financing or balance sheet", "other_material_event": "other material event",
}


def aliases(ticker: str, reference: dict[str, dict[str, str]]) -> list[str]:
    name = reference.get(ticker, {}).get("name", "")
    cleaned = re.sub(r"\s+", " ", _SUFFIXES.sub("", name.replace("(", " ").replace(")", " "))).strip(" ,.&")
    cleaned = re.sub(r"^the\s+", "", cleaned, flags=re.I)
    names = {cleaned} if cleaned else set()
    first = cleaned.split(" ")[0].rstrip(",.") if cleaned else ""
    if len(first) >= 4:
        names.add(first)
    if first.endswith(".com"):
        names.add(first[:-4])
    names.update(EXTRA_ALIASES.get(ticker, ()))
    return sorted(n for n in names if n)


def discusses(text: str, ticker: str, reference: dict[str, dict[str, str]]) -> bool:
    """True when the text itself names the company or symbol; a provider tag alone is not enough."""
    if re.search(rf"(?<![A-Za-z0-9]){re.escape(ticker)}(?![A-Za-z0-9])", text):
        return True
    lowered = text.casefold()
    return any(re.search(rf"(?<![a-z0-9]){re.escape(a.casefold())}(?![a-z0-9])", lowered)
               for a in aliases(ticker, reference))


def schema(tickers: list[str], article_ids: list[str], fields: list[str]) -> dict[str, Any]:
    evidence = {"type": "object", "additionalProperties": False, "required": ["article_id", "field", "span"],
                "properties": {"article_id": {"type": "string", "enum": article_ids},
                               "field": {"type": "string", "enum": fields}, "span": {"type": "string"}}}
    finding = {"type": "object", "additionalProperties": False,
               "required": ["ticker", "event", "evidence_status", "evidence"],
               "properties": {"ticker": {"type": "string", "enum": tickers},
                              "event": {"type": "string", "enum": list(EVENTS)},
                              "evidence_status": {"type": "string", "enum": list(EVIDENCE_STATUSES)},
                              "evidence": {"type": "array", "items": evidence}}}
    return {"type": "object", "additionalProperties": False, "required": ["findings"],
            "properties": {"findings": {"type": "array", "items": finding}}}


def model_inputs(news: dict[str, Any]) -> dict[str, Any]:
    records: list[NewsRecord] = news["_records"]
    include = news["summary_for_model"]
    return {"request_window": {"start": news["window_start"], "end": news["window_end"]},
            "eligible_tickers": news["eligible_tickers"],
            "articles": [r.for_model(include_summary=include) for r in records]}


def validate_findings(raw: Any, news: dict[str, Any], reference: dict[str, dict[str, str]]
                      ) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Accept only traceable findings; skip (and count) the rest. Never raises."""
    rejected: dict[str, int] = {}

    def reject(reason: str) -> None:
        rejected[reason] = rejected.get(reason, 0) + 1

    if not isinstance(raw, dict) or set(raw) != {"findings"} or not isinstance(raw["findings"], list):
        return [], {"invalid_output": 1}
    records = {r.article_id: r for r in news["_records"]}
    eligible = set(news["eligible_tickers"])
    allow_summary = news["summary_for_model"]
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for item in raw["findings"][:MAX_FINDINGS]:
        if (not isinstance(item, dict) or set(item) != {"ticker", "event", "evidence_status", "evidence"}
                or item["ticker"] not in eligible or item["event"] not in EVENTS
                or item["evidence_status"] not in EVIDENCE_STATUSES
                or not isinstance(item["evidence"], list) or not 1 <= len(item["evidence"]) <= MAX_EVIDENCE):
            reject("invalid_shape")
            continue
        ticker, evidence, ok = item["ticker"], [], True
        for ev in item["evidence"]:
            if not isinstance(ev, dict) or set(ev) != {"article_id", "field", "span"}:
                reject("invalid_evidence")
                ok = False
                break
            record = records.get(ev["article_id"])
            if record is None:
                reject("unknown_article")
                ok = False
                break
            if ev["field"] == "summary" and (not allow_summary or not record.summary):
                reject("field_not_supplied")
                ok = False
                break
            text = record.headline if ev["field"] == "headline" else record.summary
            span = ev["span"]
            if not isinstance(span, str) or not MIN_SPAN <= len(span) <= MAX_SPAN or span not in (text or ""):
                reject("span_not_found")
                ok = False
                break
            if ticker not in record.tickers:
                reject("ticker_not_in_article")
                ok = False
                break
            if not discusses(text, ticker, reference):
                reject("ticker_not_discussed")
                ok = False
                break
            evidence.append({"article_id": record.article_id, "field": ev["field"], "span": span,
                             "source": record.source, "published_at": record.public(include_summary=False)[
                                 "published_at"], "url": record.url})
        if not ok:
            continue
        key = (ticker, item["event"])
        previous = merged.get(key)
        if previous:
            seen = {(e["article_id"], e["span"]) for e in previous["evidence"]}
            previous["evidence"].extend(e for e in evidence if (e["article_id"], e["span"]) not in seen)
            previous["claimed_conflicting"] |= item["evidence_status"] == "conflicting"
        else:
            merged[key] = {"ticker": ticker, "event": item["event"], "evidence": evidence,
                           "claimed_conflicting": item["evidence_status"] == "conflicting"}
    findings = []
    for finding in merged.values():
        if finding.pop("claimed_conflicting"):
            accounts = {(e["article_id"], e["source"]) for e in finding["evidence"]}
            if len({a for a, _ in accounts}) < 2 or len({s for _, s in accounts}) < 2:
                reject("conflict_without_distinct_sources")
                continue
            finding["evidence_status"] = "conflicting"
        else:
            finding["evidence_status"] = "reported"
        findings.append(finding)
    for index, finding in enumerate(findings, 1):
        finding["id"] = f"news.{finding['ticker'].lower()}.{index}"
        finding["monitor"] = MONITOR[finding["event"]]
        finding["event_label"] = EVENT_LABELS[finding["event"]]
    return findings, rejected


def classify(news: dict[str, Any], *, use_llm: bool, model: JsonModel | None, reference: dict[str, dict[str, str]],
             timeout: float, usage: Usage) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return validated findings and an interpretation status separate from news coverage."""
    if news["status"] != "available":
        return [], {"mode": "not_applicable", "reason": None, "accepted": 0, "rejected": {}}
    if not use_llm:
        return [], {"mode": "not_requested", "reason": None, "accepted": 0, "rejected": {}}
    if model is None:
        return [], {"mode": "failed", "reason": "model_unavailable", "accepted": 0, "rejected": {}}
    fields = ["headline", "summary"] if news["summary_for_model"] else ["headline"]
    try:
        raw = model.complete("news_classification", model_inputs(news),
                             schema(news["eligible_tickers"], [r.article_id for r in news["_records"]], fields),
                             timeout=timeout, usage=usage)
    except ModelError as error:
        return [], {"mode": "failed", "reason": str(error), "accepted": 0, "rejected": {}}
    except Exception:
        return [], {"mode": "failed", "reason": "classification_failed", "accepted": 0, "rejected": {}}
    findings, rejected = validate_findings(raw, news, reference)
    return findings, {"mode": "llm", "reason": None, "accepted": len(findings), "rejected": rejected}
