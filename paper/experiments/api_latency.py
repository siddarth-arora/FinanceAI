"""Local API latency for offline endpoints (Section 6.5).

Needs the API running: uvicorn api.main:app --port 8000. No LLM calls are made.
    python paper/experiments/api_latency.py
"""

from __future__ import annotations

import json
import statistics
import time

import httpx

from common import RES_DIR

BASE = "http://127.0.0.1:8000/api"
REPS = 100
CASES = [
    ("GET /api/profiles", "GET", "/profiles", None),
    ("GET /api/frontier", "GET", "/frontier", None),
    ("POST /api/buckets", "POST", "/buckets", {"emphasis": "balanced", "max_volatility": 0.25}),
    ("POST /api/allocate", "POST", "/allocate", {"amount": "100000.00", "currency": "INR", "profile": "medium"}),
    ("POST /api/explain (offline)", "POST", "/explain", {"use_llm": False, "amount": "10000.00", "profile": "low"}),
]


def main() -> None:
    out = {}
    with httpx.Client(timeout=30) as client:
        for label, method, path, body in CASES:
            headers = {"Cache-Control": "no-cache"}
            client.request(method, BASE + path, json=body, headers=headers).raise_for_status()  # warm-up
            times, ok = [], 0
            for _ in range(REPS):
                tic = time.perf_counter()
                r = client.request(method, BASE + path, json=body, headers=headers)
                times.append((time.perf_counter() - tic) * 1e3)
                ok += r.status_code == 200
            times.sort()
            out[label] = {"median_ms": statistics.median(times), "p95_ms": times[int(0.95 * len(times)) - 1],
                          "success": f"{ok}/{REPS}"}
    (RES_DIR / "api_latency.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
