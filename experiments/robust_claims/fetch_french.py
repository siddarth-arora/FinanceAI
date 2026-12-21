"""Explicitly fetch and freeze Kenneth R. French daily industry returns.

This is the study's only network step and runs only when invoked:

    python -m experiments.robust_claims.fetch_french [--source DIR]

``--source`` reads already downloaded ZIP files instead of the network. The
script writes ``data/external/french/{ff10,ff30}_daily.parquet`` (value-weighted
daily returns in decimals plus the daily T-bill return ``RF``) and a manifest
with the SHA-256 of every source archive and the CRSP vintage line, because the
library revises history. Rows with any missing value are dropped and reported.
Yahoo Finance is not used here (AGENTS.md keeps it in src/download_data.py).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

from robust_claims.data import EXTERNAL_DIR, parse_french_csv, parse_french_factors

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = {"ff10": "10_Industry_Portfolios_daily_CSV.zip", "ff30": "30_Industry_Portfolios_daily_CSV.zip",
         "factors": "F-F_Research_Data_Factors_daily_CSV.zip"}


def _read(name: str, source: Path | None) -> bytes:
    if source is not None:
        return (source / name).read_bytes()
    with urllib.request.urlopen(BASE + name, timeout=60) as response:  # noqa: S310 - fixed https URL
        return response.read()


def _csv_text(blob: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        member = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
        return archive.read(member).decode("latin-1")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=None, help="directory holding the ZIP files")
    args = parser.parse_args()
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    blobs = {key: _read(name, args.source) for key, name in FILES.items()}
    texts = {key: _csv_text(blob) for key, blob in blobs.items()}
    rf = parse_french_factors(texts["factors"])
    manifest = {"retrieved": date.today().isoformat(), "source": BASE, "files": {}, "panels": {}}
    for key, name in FILES.items():
        manifest["files"][name] = {"sha256": hashlib.sha256(blobs[key]).hexdigest(),
                                   "vintage": texts[key].splitlines()[0].strip()}
    for key in ("ff10", "ff30"):
        frame = parse_french_csv(texts[key]).join(rf.rename("RF"), how="inner")
        before = len(frame)
        frame = frame.dropna()
        path = EXTERNAL_DIR / f"{key}_daily.parquet"
        frame.to_parquet(path)
        manifest["panels"][key] = {"rows": len(frame), "dropped_missing_rows": before - len(frame),
                                   "first": str(frame.index[0].date()), "last": str(frame.index[-1].date()),
                                   "assets": [c for c in frame.columns if c != "RF"],
                                   "parquet_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (EXTERNAL_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["panels"], indent=2))


if __name__ == "__main__":
    main()
