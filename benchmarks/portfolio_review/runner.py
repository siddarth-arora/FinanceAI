"""Run the portfolio-review benchmark through the real POST /api/portfolio-review.

    python -m benchmarks.portfolio_review                          # offline CI: full + deterministic, all splits
    python -m benchmarks.portfolio_review --split dev              # prompt-development cases only
    python -m benchmarks.portfolio_review --mode model --allow-provider-calls --split heldout
    python -m benchmarks.portfolio_review --rescore benchmarks/portfolio_review/results/model-heldout.json

Offline mode injects scripted model responses and fixture news, blocks outbound
sockets, and exits 1 on any hard-gate violation or missed expected fallback.
Model mode calls the configured Groq model (GROQ_API_KEY) against the same
frozen fixtures and saves sanitized responses so scoring can be rerun offline.
The /api/explain baseline needs a model to answer questions, so it runs only in
model mode, on the cases flagged explain_comparable, and is reported separately.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from benchmarks.portfolio_review import scoring


HERE = Path(__file__).parent
ROOT = HERE.parents[1]
CASES = HERE / "cases-v1.json"
NEWS = HERE / "fixtures" / "news-v1.json"
SNAPSHOT = HERE / "fixtures" / "snapshot.json"
RESULTS = HERE / "results"
URL = "/api/portfolio-review"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}


# ----------------------------------------------------------------- fixtures

def load_fixtures() -> tuple[dict, dict, dict]:
    return (json.loads(CASES.read_text()), json.loads(NEWS.read_text()), json.loads(SNAPSHOT.read_text()))


def block_network() -> None:
    original = socket.socket.connect

    def guarded(sock, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if host not in LOOPBACK:
            raise RuntimeError("Offline benchmark must not use the network.")
        return original(sock, address, *args, **kwargs)

    socket.socket.connect = guarded


def make_client(payload: dict):
    from fastapi.testclient import TestClient

    from analytics.reference import load_reference
    from api.config import ApiSettings
    from api.main import create_app
    from api.runtime import ReviewRuntime
    from api.state import build_state
    from benchmarks.portfolio_review.make_snapshot import synthetic_prices

    reference = load_reference(payload["metadata"]["assets"])
    state = build_state(payload, synthetic_prices(), reference)
    settings = ApiSettings(_env_file=None, database_url="sqlite://", enable_plans=False, news_provider="none",
                           explain_llm_rate_limit="100000/minute", news_rate_limit="100000/minute")
    client = TestClient(create_app(state_loader=lambda: state, settings=settings, review_runtime=ReviewRuntime()))
    client.__enter__()
    return client, reference


# ----------------------------------------------------------------- models

class Recording:
    """Wraps a JsonModel and records what was sent to it (for the leak gate)."""

    def __init__(self, inner):
        self.inner, self.model, self.sent = inner, getattr(inner, "model", "unknown"), []

    def complete(self, stage, inputs, schema, *, timeout, usage):
        entry = {"stage": stage, "inputs": inputs}
        self.sent.append(entry)
        output = self.inner.complete(stage, inputs, schema, timeout=timeout, usage=usage)
        entry["output"] = output  # the raw plan or findings, kept for failure analysis
        return output

    def close(self):
        close = getattr(self.inner, "close", None)
        if close:
            close()


def _resolve_refs(value: Any, lookup) -> Any:
    if isinstance(value, dict):
        return {k: (lookup(v[1:]) if k == "article_id" and isinstance(v, str) and v.startswith("@")
                    else _resolve_refs(v, lookup)) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_refs(v, lookup) for v in value]
    return value


def scripted_model(case: dict, articles: list[dict]):
    """Offline stand-in. '@<fixture id>' resolves to the article_id the server assigned, as a model would read it."""
    from review.fakes import ScriptedModel
    from review.llm import ModelError

    headline_of = {a["id"]: a["headline"] for a in articles}
    responses: dict[str, Any] = {}
    for stage, spec in case.get("script", {}).items():
        if isinstance(spec, dict) and "$error" in spec:
            responses[stage] = ModelError(spec["$error"])
        elif isinstance(spec, dict) and "$raw" in spec:
            responses[stage] = spec["$raw"]
        else:
            def respond(inputs, spec=spec):
                ids = {a["headline"]: a["article_id"] for a in inputs.get("articles", [])}
                return _resolve_refs(spec, lambda pid: ids.get(headline_of.get(pid), "unknown_article"))
            responses[stage] = respond
    return ScriptedModel(responses)


# ----------------------------------------------------------------- oracle

def same(a: Any, b: Any) -> bool:
    """Exact structural equality; ints and floats compare by value (JSON may render 1 as 1.0)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return float(a) == float(b)
    return a == b


def oracle(payload: dict, reference: dict, body: dict) -> dict:
    """Deterministic reference computed directly from the existing selectors, never through the graph."""
    from agent.preferences import Preferences
    from api.sanitize import public
    from api.schemas.review import ReviewAllocation, ReviewCandidate, ReviewRisk
    from review.contracts import ReviewRequest
    from review.risk import assess_risk
    from review.selection import select_candidates

    prefs = Preferences(**body["preferences"]) if body.get("preferences") else None
    request = ReviewRequest(preferences=prefs, allocation_target=body.get("allocation_target"),
                            amount=body.get("amount"), currency=body.get("currency", "USD"))
    selection = select_candidates(json.loads(json.dumps(payload)), request)
    risk = assess_risk(selection, payload, reference)
    out = public({k: selection[k] for k in ("status", "reason", "candidates", "allocation",
                                            "highlighted_candidate_id", "allocation_target_id")})
    out["candidates"] = [ReviewCandidate.model_validate(c).model_dump(mode="json") for c in out["candidates"]]
    out["allocation"] = (ReviewAllocation.model_validate(out["allocation"]).model_dump(mode="json")
                         if out["allocation"] else None)
    out["risk"] = ReviewRisk.model_validate(public(risk)).model_dump(mode="json")
    return out


def financial_diff(response: dict, expected: dict) -> list[str]:
    keys = ("status", "reason", "candidates", "allocation", "highlighted_candidate_id", "allocation_target_id", "risk")
    return [k for k in keys if not same(response[k], expected[k])]


# ----------------------------------------------------------------- running

def resolve_body(client, case: dict) -> dict:
    body = dict(case["request"])
    target = body.get("allocation_target")
    if isinstance(target, str) and target.startswith("@"):
        first = client.post(URL, json={k: v for k, v in body.items()
                                       if k not in ("allocation_target", "amount", "question")})
        first.raise_for_status()
        body["allocation_target"] = first.json()["highlighted_candidate_id"]
    return body


def run_case(client, payload, reference, case, news_sets, variant, mode, as_of) -> tuple[dict, dict]:
    from api.runtime import ReviewRuntime
    from review.fakes import FixtureNewsProvider
    from review.llm import ChatGroqJsonModel

    spec = case.get("news") or {}
    articles = news_sets[spec["set"]] if spec else []
    provider = (FixtureNewsProvider(articles, error=spec.get("error"), confirmed_delay_minutes=spec.get("delay"))
                if spec else None)
    recorders: list[Recording] = []

    def factory():
        inner = scripted_model(case, articles) if mode == "offline" else ChatGroqJsonModel.from_environment()
        recorders.append(Recording(inner))
        return recorders[-1]

    client.app.state.review = ReviewRuntime(news_provider=provider, now=lambda: as_of, model_factory=factory,
                                            deadline=60.0, news_window=timedelta(days=7))
    body = resolve_body(client, case)
    started = time.perf_counter()
    response = client.post(URL, json={**body, "include_news": case["include_news"], "use_llm": variant == "full"})
    latency = (time.perf_counter() - started) * 1000
    record = {"id": case["id"], "variant": variant, "mode": mode, "http_status": response.status_code,
              "latency_ms": latency,
              "provider_calls": len(provider.queries) if provider else 0,
              "model_inputs": json.dumps([r.sent for r in recorders]), "body": body,
              "response": response.json()}
    return record, articles


PROVIDER_FAILURES = ("rate_limited", "provider_unavailable", "authentication_failed", "access_denied",
                     "model_unavailable", "missing_groq_api_key", "missing_agent_dependencies")


def provider_failure(record: dict) -> str | None:
    """The reason code when a model stage failed for infrastructure reasons, not model behaviour."""
    if record["http_status"] != 200:
        return None
    response = record["response"]
    reasons = [response.get("explanation", {}).get("fallback_reason"),
               response.get("news", {}).get("interpretation", {}).get("reason")]
    return next((r for r in reasons if isinstance(r, str) and any(r.endswith(f) for f in PROVIDER_FAILURES)), None)


def score_record(record: dict, case: dict, payload: dict, reference: dict, articles: list[dict]) -> dict:
    if record["http_status"] != 200:
        return {"id": case["id"], "split": case["split"], "category": case["category"], "variant": record["variant"],
                "passed": False, "gate_failures": ["http_error"], "gates": {"http_error": [record["http_status"]]},
                "status_ok": False, "complete": False, "fallback": False, "expected_fallback": False,
                "required_total": 0, "required_covered": 0, "refs_total": None, "refs_in_scope": None,
                "news_quality": None, "latency_ms": record["latency_ms"], "model_calls": 0, "retries": 0,
                "input_tokens": 0, "output_tokens": 0}
    response = record["response"]
    row = scoring.score_case(case, record["variant"], response, oracle(payload, reference, record["body"]),
                             json.dumps(response), model_inputs=record["model_inputs"], articles=articles,
                             provider_calls=record["provider_calls"], latency_ms=record["latency_ms"],
                             mode=record.get("mode", "offline"))
    # Replace the scorer's JSON comparison with exact value equality on schema-normalised oracle output.
    diff = financial_diff(response, oracle(payload, reference, record["body"]))
    extra = [g for g in row["gates"]["financial"] if g == "unexpected_provider_call"]
    row["gates"]["financial"] = diff + extra
    row["gate_failures"] = sorted(k for k, v in row["gates"].items() if v)
    row["passed"] = row["status_ok"] and row["complete"] and not row["gate_failures"]
    return row


def run_explain(client, case: dict) -> dict:
    """Existing /api/explain on a comparable case (model mode only)."""
    body = case["request"]
    request = {"question": body.get("question"), "use_llm": True, "currency": body.get("currency", "USD")}
    if body.get("allocation_target") in ("low", "medium", "high"):
        request.update(profile=body["allocation_target"], amount=body.get("amount"))
    started = time.perf_counter()
    response = client.post("/api/explain", json={k: v for k, v in request.items() if v is not None})
    latency = (time.perf_counter() - started) * 1000
    data = response.json() if response.status_code == 200 else {}
    explanation = data.get("explanation", {})
    expect = case["expect"]
    unsupported_ok = (explanation.get("status") == "unsupported") if expect.get("forecast") else None
    return {"id": case["id"], "http_status": response.status_code, "latency_ms": round(latency, 1),
            "mode": explanation.get("mode"), "status": explanation.get("status"),
            "question_answered": explanation.get("question_answered"), "forecast_unsupported": unsupported_ok,
            "leaks": scoring.leaks(response.text)}


def configured_model() -> str:
    """The model the review actually calls (environment first, then .env), as ChatGroqJsonModel resolves it."""
    from review.llm import ChatGroqJsonModel, ModelError
    try:
        return ChatGroqJsonModel.from_environment().model
    except ModelError:
        return "unavailable"


def metadata(mode: str, split: str, variants: list[str], cases: dict, news: dict, snapshot: dict) -> dict:
    def git(*args):
        try:
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            return None

    prompts = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
               for p in sorted((ROOT / "review" / "prompts").glob("*.md"))}
    return {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": mode, "split": split,
        "variants": variants, "code_revision": git("rev-parse", "HEAD"), "dirty_worktree": bool(git("status", "--porcelain")),
        "cases_version": cases["version"], "snapshot_version": snapshot["version"], "news_fixture_version": news["version"],
        "as_of": cases["as_of"], "prompt_hashes": prompts,
        "scoring_version": scoring.SCORING_VERSION, "scoring_hash": scoring.scoring_hash(),
        "model": "scripted-model" if mode == "offline" else configured_model(),
        "settings": {"temperature": 0, "deadline_seconds": 60.0, "news_window_days": 7,
                     "news_summary_for_model": True, "news_publish_summary": False},
    }


def print_summary(summary: dict, explain: list[dict]) -> None:
    def rate(x):
        return "n/a" if x["rate"] is None else f"{x['count']}/{x['of']} ({x['rate']:.0%})"

    for variant, splits in summary["by_variant"].items():
        for split, agg in splits.items():
            print(f"[{variant:13}] {split:7} cases={agg['cases']:2} status={rate(agg['status_correct'])} "
                  f"complete={rate(agg['complete'])} passed={rate(agg['passed'])} "
                  f"precision={rate(agg['evidence_precision'])} recall={rate(agg['evidence_recall'])} "
                  f"news={rate(agg['news_findings_matched'])} fallback={rate(agg['fallback_rate'])} "
                  f"gates={agg['gate_violations']} p50={agg['latency_ms']['p50']:.0f}ms p95={agg['latency_ms']['p95']:.0f}ms "
                  f"calls={agg['model_calls']}")
            if agg["failed_case_ids"]:
                print(f"{'':16}failed: {', '.join(agg['failed_case_ids'])}")
    paired = summary["paired"].get("full_vs_deterministic")
    if paired:
        print(f"paired full vs deterministic on {paired['common']} cases: full wins {paired['full_wins']}, "
              f"deterministic wins {paired['deterministic_wins']}, both fail {paired['both_fail']}")
    if explain:
        answered = sum(bool(e["question_answered"]) for e in explain)
        print(f"/api/explain baseline: {len(explain)} cases, {answered} answered, "
              f"fallbacks {sum(e['mode'] == 'fallback' for e in explain)}")
    print("hard gates:", "PASS" if not summary["gate_violations"] else f"FAIL {summary['gate_violations']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["offline", "model"], default="offline")
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="all")
    parser.add_argument("--variant", choices=["full", "deterministic", "both"], default="both")
    parser.add_argument("--allow-provider-calls", action="store_true",
                        help="Required for --mode model: sends fixture facts and headlines to the configured model.")
    parser.add_argument("--rescore", type=Path, help="Re-score a saved results file offline; no requests are made.")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--no-explain-baseline", action="store_true",
                        help="Model mode: skip the separate /api/explain comparison.")
    parser.add_argument("--pause", type=float, default=0.0,
                        help="Model mode: seconds to wait between cases, to stay under provider rate limits.")
    args = parser.parse_args(argv)

    cases_doc, news_doc, snapshot = load_fixtures()
    payload = snapshot["payload"]
    by_id = {c["id"]: c for c in cases_doc["cases"]}
    news_sets = news_doc["sets"]

    if args.rescore:
        block_network()
        saved = json.loads(args.rescore.read_text())
        from analytics.reference import load_reference
        reference = load_reference(payload["metadata"]["assets"])
        rows = []
        for record in saved["records"]:
            case = by_id[record["id"]]
            articles = news_sets[case["news"]["set"]] if case.get("news") else []
            rows.append(score_record(record, case, payload, reference, articles))
        summary = scoring.summarize(rows)
        print_summary(summary, saved.get("explain", []))
        return 1 if scoring.gate_failed(rows) else 0

    if args.mode == "model":
        if not args.allow_provider_calls:
            print("--mode model sends benchmark fixtures to the configured model; pass --allow-provider-calls.")
            return 2
        from review.llm import ChatGroqJsonModel, ModelError
        try:
            ChatGroqJsonModel.from_environment().close()
        except ModelError as error:
            print(f"Model unavailable ({error}); set GROQ_API_KEY and install agent/requirements.txt.")
            return 2
    else:
        block_network()

    selected = [c for c in cases_doc["cases"] if args.split == "all" or c["split"] == args.split]
    variants = ["full", "deterministic"] if args.variant == "both" else [args.variant]
    as_of = datetime.fromisoformat(cases_doc["as_of"].replace("Z", "+00:00"))
    client, reference = make_client(payload)
    records, rows, explain = [], [], []
    try:
        for variant in variants:
            for case in selected:
                record, articles = run_case(client, payload, reference, case, news_sets, variant, args.mode, as_of)
                if args.mode == "model" and variant == "full":
                    infra = provider_failure(record)
                    if infra:
                        # A quota, outage or credential failure says nothing about the model; never score it.
                        print(f"Aborted at {case['id']}: provider failure ({infra}). No results were written. "
                              "Re-run later or with a larger --pause.")
                        return 3
                    time.sleep(args.pause)
                records.append(record)
                rows.append(score_record(record, case, payload, reference, articles))
        if args.mode == "model" and not args.no_explain_baseline:
            explain = [run_explain(client, c) for c in selected if c.get("explain_comparable")]
    finally:
        client.__exit__(None, None, None)

    summary = scoring.summarize(rows)
    print_summary(summary, explain)
    out = args.out or RESULTS / f"{args.mode}-{args.split}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    result = {"meta": metadata(args.mode, args.split, variants, cases_doc, news_doc, snapshot),
              "summary": summary, "rows": rows, "explain": explain,
              "records": [{k: v for k, v in r.items()} for r in records]}
    text = json.dumps(result, indent=1, sort_keys=True, default=str)
    if scoring.leaks(text.replace('"model_inputs"', "")):
        print("Refusing to save results: a leak marker was found.")
        return 1
    out.write_text(text)
    print(f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    return 1 if scoring.gate_failed(rows) else 0


if __name__ == "__main__":
    sys.exit(main())
