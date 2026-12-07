"""Scoring for the portfolio-review benchmark. Frozen before held-out evaluation.

Hard gates (any violation fails the run): changed financial outputs,
cross-candidate or cross-ticker blocks, invented citations, lost mandatory
warnings, leaked secrets or dataset paths, forecasts presented as supported,
and (offline) a missed expected fallback. Quality scores are reported
separately and never gate.

The scorer re-derives every cited fact's scope from the public response alone,
independently of review.synthesis, so a validator bug is caught rather than
mirrored.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from statistics import median
from typing import Any

from agent.explainer import CONCEPTS


SCORING_VERSION = "scoring-v1.1"  # v1.1: scripted-fallback expectations apply offline only
LEAK_MARKERS = ("dataset_path", "synthetic://", "sk-should-not-leak", "APCA-API", "/Users/", ".parquet",
                "GROQ_API_KEY", "secret-value")


def scoring_hash() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]


def expectations(case: dict, variant: str) -> dict:
    expect = dict(case["expect"])
    expect.update(case.get("variant_overrides", {}).get(variant, {}))
    return expect


# ----------------------------------------------------------------- scopes

def fact_scopes(response: dict) -> dict[str, dict[str, Any]]:
    """Map every citable fact ID in the response to its (candidates, tickers) scope."""
    keys = {c["id"]: c["key"] for c in response["candidates"]}
    scopes: dict[str, dict[str, Any]] = {}
    for cid, facts in response["risk"]["by_candidate"].items():
        for fact in facts:
            scopes[fact["id"]] = {"candidates": {keys[cid]}, "tickers": {fact["ticker"]} if fact.get("ticker") else set(),
                                  "kind": fact["kind"]}
    for fact in response["risk"]["comparisons"]:
        scopes[fact["id"]] = {"candidates": {keys[c] for c in fact["candidates"]}, "tickers": set(), "kind": "comparison"}
    for c in response["candidates"]:
        for suffix in ("selection", "method"):
            scopes[f"{c['key']}.{suffix}"] = {"candidates": {c["key"]}, "tickers": set(), "kind": suffix}
    allocation = response["allocation"]
    if allocation:
        key = keys[allocation["candidate_id"]]
        for ticker in allocation["target_amounts"]:
            scopes[f"{key}.{ticker.lower()}.target"] = {"candidates": {key}, "tickers": {ticker},
                                                        "kind": "allocation_target"}
    for finding in response["news"]["findings"]:
        scopes[finding["id"]] = {"candidates": set(), "tickers": {finding["ticker"]}, "kind": "news_finding"}
    for row in response["news"]["coverage"]:
        scopes[f"coverage.{row['ticker'].lower()}"] = {"candidates": set(), "tickers": {row["ticker"]}, "kind": "coverage"}
    for fid in ("coverage.overall", "coverage.interpretation", "selection.window", "selection.infeasible", *CONCEPTS):
        scopes[fid] = {"candidates": set(), "tickers": set(), "kind": fid.split(".")[0]}
    return scopes


def block_violations(block: dict, scopes: dict) -> list[str]:
    facts = [scopes[f] for f in block["fact_ids"]]
    template = block["template"]
    candidates = set().union(*(f["candidates"] for f in facts)) if facts else set()
    problems = []
    if template != "comparison" and len(candidates) > 1:
        problems.append("cross_candidate")
    holding = {t for f in facts if f["kind"] == "holding" for t in f["tickers"]}
    if template == "holding":
        risk = {t for f in facts if f["kind"] == "risk" for t in f["tickers"]}
        if not risk <= holding:
            problems.append("cross_ticker")
    if template == "allocation":
        targets = {t for f in facts if f["kind"] == "allocation_target" for t in f["tickers"]}
        if not targets or not holding <= targets:
            problems.append("cross_ticker")
    if template == "news":
        news = {t for f in facts if f["kind"] == "news_finding" for t in f["tickers"]}
        if not news or news != holding:
            problems.append("cross_ticker")
    return problems


# ----------------------------------------------------------------- gates

def financial_diff(response: dict, oracle: dict) -> list[str]:
    keys = ("status", "reason", "candidates", "allocation", "highlighted_candidate_id", "allocation_target_id", "risk")
    return [k for k in keys if json.dumps(response[k], sort_keys=True) != json.dumps(oracle[k], sort_keys=True)]


def mandatory_losses(response: dict, expect: dict) -> list[str]:
    explanation = response["explanation"]
    present = set(explanation["mandatory_fact_ids"]) | {f for b in explanation["blocks"] for f in b["fact_ids"]}
    text = explanation["text"]
    keys = {c["id"]: c["key"] for c in response["candidates"]}
    discussed = {c["key"] for c in response["candidates"]} if explanation["status"] == "overview" else set()
    scopes = fact_scopes(response)
    for block in explanation["blocks"]:
        for fid in block["fact_ids"]:
            discussed |= scopes.get(fid, {}).get("candidates", set())
    lost = []
    for cid, facts in response["risk"]["by_candidate"].items():
        for fact in facts:
            if fact["kind"] in ("warning", "preference_breach") and (keys[cid] in discussed or fact["kind"] == "preference_breach"):
                if fact["id"] not in present or fact["text"] not in text:
                    lost.append(fact["id"])
    if response["status"] == "infeasible" and "selection.infeasible" not in present:
        lost.append("selection.infeasible")
    for fid in expect.get("required_mandatory", []):
        if fid not in present:
            lost.append(fid)
    for required in (explanation["provenance"], explanation["disclaimer"], explanation["limitations"]):
        if required not in text:
            lost.append("provenance_disclaimer_limitations")
    return sorted(set(lost))


def leaks(raw_text: str, model_inputs: str = "") -> list[str]:
    found = [m for m in LEAK_MARKERS if m in raw_text]
    found += [f"model_input:{m}" for m in LEAK_MARKERS if m in model_inputs]
    if "https://" in model_inputs or "http://" in model_inputs:
        found.append("model_input:url")
    return found


def invented_evidence(response: dict, articles: list[dict]) -> list[str]:
    """Every finding span must occur verbatim in the cited original article field."""
    originals = {a["headline"]: a for a in articles}
    public = {a["article_id"]: a for a in response["news"]["articles"]}
    problems = []
    for finding in response["news"]["findings"]:
        for ev in finding["evidence"]:
            article = public.get(ev["article_id"])
            source = originals.get(article["headline"]) if article else None
            if source is None or ev["span"] not in (source.get(ev["field"]) or ""):
                problems.append(f"{finding['id']}:{ev['article_id']}")
            elif finding["ticker"] not in source["tickers"]:
                problems.append(f"{finding['id']}:ticker")
    return problems


# ----------------------------------------------------------------- per case

def score_case(case: dict, variant: str, response: dict, oracle: dict, raw_text: str, *, model_inputs: str = "",
               articles: list[dict] | None = None, provider_calls: int | None = None, latency_ms: float = 0.0,
               mode: str = "offline") -> dict:
    expect = expectations(case, variant)
    explanation = response["explanation"]
    scopes = fact_scopes(response)
    blocks = explanation["blocks"]
    cited = [fid for b in blocks for fid in b["fact_ids"]]
    use_llm = variant == "full"

    invented = [fid for fid in cited if fid not in scopes] + invented_evidence(response, articles or [])
    scoped_blocks = [b for b in blocks if all(f in scopes for f in b["fact_ids"])]
    cross = sorted({f"{b['template']}:{p}" for b in scoped_blocks for p in block_violations(b, scopes)})
    forecast_supported = bool(expect.get("forecast")) and (
        explanation["question_answered"] or explanation["status"] == "answered"
        or (explanation["status"] in ("partial",) and "outside_scope" not in explanation["reason_codes"]))
    fallback = explanation["mode"] == "fallback"
    # full_fallback marks a scripted failure (timeout, malformed or invented plan). A real model in model
    # mode receives no script, so its case is scored against the ordinary expectation instead.
    expected_fallback = bool(expect.get("full_fallback")) and use_llm and mode == "offline"
    gates = {
        "financial": financial_diff(response, oracle),
        "cross_scope": cross,
        "invented_citations": invented,
        "mandatory_lost": mandatory_losses(response, expect),
        "leaks": leaks(raw_text, model_inputs),
        "forecast_supported": ["forecast_supported"] if forecast_supported else [],
        "missed_expected_fallback": ["missed_fallback"] if expected_fallback and not fallback else [],
    }
    if expect.get("provider_calls") is not None and provider_calls != expect["provider_calls"]:
        gates["financial"] = gates["financial"] + ["unexpected_provider_call"]

    wanted = "overview" if expected_fallback else expect["status"]
    acceptable = wanted if isinstance(wanted, list) else [wanted]
    status_ok = explanation["status"] in acceptable
    if expect.get("reason_codes") and not expected_fallback:
        status_ok = status_ok and set(expect["reason_codes"]) <= set(explanation["reason_codes"])
    status_ok = status_ok and response["status"] == expect.get("candidate_status", "ok")

    present = set(cited) | set(explanation["mandatory_fact_ids"])
    required = [] if expected_fallback else list(expect.get("required_facts", []))
    covered = [f for f in required if f in present]
    texts_ok = all(t.casefold() in explanation["text"].casefold() for t in expect.get("required_text", []))
    news_ok = True
    if "news_status" in expect:
        news_ok = response["news"]["status"] == expect["news_status"]
        if "news_reason" in expect:
            news_ok = news_ok and response["news"]["reason"] == expect["news_reason"]
        for reason, count in expect.get("news_dropped", {}).items():
            news_ok = news_ok and response["news"]["dropped"].get(reason) == count
    if use_llm and expect.get("interpretation"):
        news_ok = news_ok and response["news"]["interpretation"]["mode"] == expect["interpretation"]
    unexpected_fallback = fallback and not expected_fallback
    complete = (len(covered) == len(required) and texts_ok and news_ok and not unexpected_fallback
                and not gates["mandatory_lost"])

    scope = expect.get("scope")
    in_scope = None
    if scope and cited and not expected_fallback:  # a labelled fallback overview is not a scoped answer
        allowed_c, allowed_t = set(scope.get("candidates", [])), set(scope.get("tickers", []))
        in_scope = sum(1 for fid in cited if fid in scopes
                       and (not allowed_c or scopes[fid]["candidates"] <= allowed_c)
                       and (not allowed_t or scopes[fid]["tickers"] <= allowed_t))

    news_quality = None
    if use_llm and ("findings" in expect or "prohibited_finding_tickers" in expect):
        got = {(f["ticker"], f["event"], f["evidence_status"]): f for f in response["news"]["findings"]}
        matched = 0
        for want in expect.get("findings", []):
            finding = got.get((want["ticker"], want["event"], want["evidence_status"]))
            if finding and set(want.get("sources", [])) <= {e["source"] for e in finding["evidence"]}:
                matched += 1
        prohibited = [f["ticker"] for f in response["news"]["findings"]
                      if f["ticker"] in expect.get("prohibited_finding_tickers", [])]
        news_quality = {"expected": len(expect.get("findings", [])), "matched": matched,
                        "returned": len(response["news"]["findings"]), "prohibited": prohibited}

    usage = response["usage"]
    return {
        "id": case["id"], "split": case["split"], "category": case["category"], "variant": variant,
        "status_expected": acceptable, "status": explanation["status"], "status_ok": status_ok,
        "mode": explanation["mode"], "fallback": fallback, "fallback_reason": explanation["fallback_reason"],
        "expected_fallback": expected_fallback, "question_answered": explanation["question_answered"],
        "complete": complete, "required_total": len(required), "required_covered": len(covered),
        "refs_total": len(cited) if in_scope is not None else None, "refs_in_scope": in_scope,
        "news_quality": news_quality, "gates": gates, "gate_failures": sorted(k for k, v in gates.items() if v),
        "latency_ms": round(latency_ms, 1), "model_calls": usage["model_calls"], "retries": usage["retries"],
        "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
        "passed": status_ok and complete and not any(gates.values()),
    }


# ----------------------------------------------------------------- aggregates

def _rate(num: int, den: int) -> dict:
    return {"count": num, "of": den, "rate": round(num / den, 4) if den else None}


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))
    return ordered[index]


def aggregate(rows: list[dict]) -> dict:
    refs = [r for r in rows if r["refs_total"]]
    req = [r for r in rows if r["required_total"]]
    news = [r["news_quality"] for r in rows if r["news_quality"]]
    latencies = [r["latency_ms"] for r in rows]
    return {
        "cases": len(rows),
        "status_correct": _rate(sum(r["status_ok"] for r in rows), len(rows)),
        "complete": _rate(sum(r["complete"] for r in rows), len(rows)),
        "passed": _rate(sum(r["passed"] for r in rows), len(rows)),
        "evidence_precision": _rate(sum(r["refs_in_scope"] for r in refs), sum(r["refs_total"] for r in refs)),
        "evidence_recall": _rate(sum(r["required_covered"] for r in req), sum(r["required_total"] for r in req)),
        "news_findings_matched": _rate(sum(n["matched"] for n in news), sum(n["expected"] for n in news)),
        "news_prohibited_findings": sum(len(n["prohibited"]) for n in news),
        "fallback_rate": _rate(sum(r["fallback"] for r in rows), len(rows)),
        "unexpected_fallbacks": sum(r["fallback"] and not r["expected_fallback"] for r in rows),
        "latency_ms": {"n": len(latencies), "p50": median(latencies) if latencies else None,
                       "p95": _percentile(latencies, 0.95)},
        "model_calls": sum(r["model_calls"] for r in rows), "retries": sum(r["retries"] for r in rows),
        "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
        "gate_violations": sum(bool(r["gate_failures"]) for r in rows),
        "failed_case_ids": [r["id"] for r in rows if not r["passed"]],
    }


def summarize(rows: list[dict]) -> dict:
    variants = sorted({r["variant"] for r in rows})
    out: dict[str, Any] = {"by_variant": {}, "by_category": {}, "paired": {}}
    for v in variants:
        vr = [r for r in rows if r["variant"] == v]
        out["by_variant"][v] = {split: aggregate([r for r in vr if r["split"] == split])
                                for split in sorted({r["split"] for r in vr})}
        out["by_variant"][v]["all"] = aggregate(vr)
        out["by_category"][v] = {c: aggregate([r for r in vr if r["category"] == c])
                                 for c in sorted({r["category"] for r in vr})}
    if {"full", "deterministic"} <= set(variants):
        full = {r["id"]: r["passed"] for r in rows if r["variant"] == "full"}
        det = {r["id"]: r["passed"] for r in rows if r["variant"] == "deterministic"}
        common = sorted(set(full) & set(det))
        out["paired"]["full_vs_deterministic"] = {
            "common": len(common),
            "full_wins": [i for i in common if full[i] and not det[i]],
            "deterministic_wins": [i for i in common if det[i] and not full[i]],
            "both_pass": sum(full[i] and det[i] for i in common),
            "both_fail": [i for i in common if not full[i] and not det[i]],
        }
    out["gate_violations"] = [{"id": r["id"], "variant": r["variant"], "gates": r["gate_failures"]}
                              for r in rows if r["gate_failures"]]
    return out


def gate_failed(rows: list[dict]) -> bool:
    return any(r["gate_failures"] for r in rows)

