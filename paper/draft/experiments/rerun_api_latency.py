"""Re-run paper/experiments/api_latency.py with output in paper/draft/results/.

Needs the API on :8000 (uvicorn api.main:app --port 8000). Offline endpoints only.
"""

from __future__ import annotations

import sys
from pathlib import Path

DRAFT = Path(__file__).resolve().parents[1]
REPO = DRAFT.parents[1]
sys.path.insert(0, str(REPO / "paper" / "experiments"))

import common  # noqa: E402

common.RES_DIR = DRAFT / "results"

import api_latency  # noqa: E402

if __name__ == "__main__":
    api_latency.main()
