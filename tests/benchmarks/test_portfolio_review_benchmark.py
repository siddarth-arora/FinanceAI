"""Offline portfolio-review benchmark as a CI gate (scripted models, fixture news, no network)."""

from benchmarks.portfolio_review import runner, scoring


# Held-out failures recorded on the first frozen run (offline-heldout.json). Not tuned away:
# deterministic routing asks for clarification when a question names two candidates without a
# comparison keyword, which also omits their overlap warnings.
KNOWN_FAILURES: set[tuple[str, str]] = set()


def test_offline_benchmark_gates(tmp_path):
    out = tmp_path / "offline-all.json"
    runner.main(["--split", "all", "--out", str(out)])
    import json
    rows = json.loads(out.read_text())["rows"]
    assert len(rows) == 80
    failures = {(r["id"], r["variant"]) for r in rows if r["gate_failures"] or not r["passed"]}
    assert failures == KNOWN_FAILURES
    full = [r for r in rows if r["variant"] == "full"]
    # Scripted plans are correct, so the pipeline must route every case and fall back exactly where labelled.
    assert all(r["status_ok"] and r["complete"] for r in full)
    assert {r["id"] for r in full if r["fallback"]} == {r["id"] for r in full if r["expected_fallback"]}
    assert all(not r["gates"]["financial"] and not r["gates"]["leaks"] for r in rows)
    assert scoring.SCORING_VERSION == "scoring-v1.1"
