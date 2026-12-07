"""Regenerate the frozen benchmark snapshot (synthetic prices, never the private dataset).

    python -m benchmarks.portfolio_review.make_snapshot

The snapshot is committed; regenerate only deliberately, then bump SNAPSHOT_VERSION
and re-label any case whose expectations depend on weights.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src import pipeline
from src.config import TICKERS


SNAPSHOT_VERSION = "synthetic-v1"
FIXTURES = Path(__file__).parent / "fixtures"


def synthetic_prices() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    index = pd.bdate_range("2023-01-02", periods=420, name="Date")
    assets = np.arange(len(TICKERS))
    daily = 0.0003 + assets * 0.00008 + rng.normal(0.0, 0.008 + assets * 0.0015, (len(index), len(TICKERS)))
    return pd.DataFrame(100 * np.cumprod(1 + daily, axis=0), index=index, columns=list(TICKERS))


def build_payload() -> dict:
    prices = synthetic_prices()
    original = (pipeline.load_stock_prices, pipeline.FRONTIER_POINTS)
    try:
        pipeline.load_stock_prices = lambda: prices
        pipeline.FRONTIER_POINTS = 20
        payload = pipeline.run_mpt_analysis().to_dict()
    finally:
        pipeline.load_stock_prices, pipeline.FRONTIER_POINTS = original
    payload["metadata"]["dataset_path"] = "synthetic://benchmark"
    return payload


if __name__ == "__main__":
    FIXTURES.mkdir(exist_ok=True)
    path = FIXTURES / "snapshot.json"
    path.write_text(json.dumps({"version": SNAPSHOT_VERSION, "payload": build_payload()}, indent=1,
                               allow_nan=False))
    print(f"wrote {path}")
