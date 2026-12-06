"""Frozen synthetic snapshot (committed benchmark fixture); no private dataset, no network."""

import json
import socket
from datetime import datetime, timezone
from pathlib import Path

import pytest

from analytics.reference import load_reference


SNAPSHOT = Path(__file__).resolve().parents[2] / "benchmarks" / "portfolio_review" / "fixtures" / "snapshot.json"
NOW = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def prevent_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Review tests must not use the network.")

    monkeypatch.setattr(socket.socket, "connect", blocked)


@pytest.fixture(scope="session")
def snapshot_payload():
    return json.loads(SNAPSHOT.read_text())["payload"]


@pytest.fixture
def payload(snapshot_payload):
    return json.loads(json.dumps(snapshot_payload))


@pytest.fixture(scope="session")
def reference(snapshot_payload):
    return load_reference(snapshot_payload["metadata"]["assets"])


@pytest.fixture
def now():
    return NOW


def article(aid, tickers, headline, *, hours_ago=5, source="Synthetic Wire", summary=None, url=None):
    from datetime import timedelta

    published = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return {"id": aid, "tickers": list(tickers), "headline": headline, "source": source,
            "published_at": published, "summary": summary,
            "url": url if url is not None else f"https://example.com/synthetic/{aid}"}
