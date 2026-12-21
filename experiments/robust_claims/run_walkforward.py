"""Walk-forward study of explanation-claim robustness and out-of-sample validity.

    python -m experiments.robust_claims.run_walkforward CONFIG.json [--workers 8]

For every rebalance date t (every ``step`` trading days) the script

1. estimates the analysis on the window [t - window, t) with the unchanged
   baseline optimiser (EW, GMV, MS);
2. builds the catalogue of claims that are true for that analysis;
3. scores every claim under each configured resampling scheme (support matrix
   of ``draws`` resampled analyses);
4. records each claim's out-of-sample outcome for every horizon H: persistence
   in the analysis re-estimated at t + H, or realisation over [t, t + H).

Seeds derive from (config seed, date index, scheme index) through NumPy's
SeedSequence, so results do not depend on worker scheduling. Output goes to
``experiments/robust_claims/results/<name>/``: ``claims.parquet`` (one row per
claim and date), ``dates.json`` (per-date diagnostics) and ``config.json``.
"""

from __future__ import annotations

import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from robust_claims.analysis import analyse
from robust_claims.claims import catalogue
from robust_claims.data import ReturnPanel, load_french_panel, load_system_panel
from robust_claims.outcomes import outcome, realised_state
from robust_claims.scoring import UNDEFINED, support, support_matrix

RESULTS = Path(__file__).resolve().parent / "results"
_PANEL: ReturnPanel | None = None
_CONFIG: dict | None = None


def load_panel(config: dict) -> ReturnPanel:
    if config["panel"] == "system10":
        return load_system_panel()
    return load_french_panel(config["panel"], start=config.get("start", "1990-01-01"), end=config.get("end"))


def rebalance_indices(n: int, window: int, step: int, horizon_max: int) -> list[int]:
    return list(range(window, n - horizon_max + 1, step))


def _init(config: dict) -> None:
    global _PANEL, _CONFIG
    _CONFIG = config
    _PANEL = load_panel(config)


def run_date(k: int, t: int) -> tuple[list[dict], dict]:
    config, panel = _CONFIG, _PANEL
    window, assets = config["window"], panel.assets
    R = panel.returns.to_numpy()
    F = panel.rf_daily.to_numpy()
    r_win, f_win = R[t - window:t], F[t - window:t]
    base = analyse(r_win, f_win, assets)
    claims = catalogue(base)
    started = time.perf_counter()
    scores: dict[str, np.ndarray] = {}
    undefined_share: dict[str, float] = {}
    for s_index, spec in enumerate(config["schemes"]):
        seed = np.random.SeedSequence([config["seed"], k, s_index])
        rng = np.random.default_rng(seed)
        draws = spec.get("draws", config["draws"])
        m = support_matrix(claims, r_win, f_win, base, spec["scheme"], draws, rng,
                           block_mean=spec.get("block_mean", 21.0), reoptimise=spec.get("reoptimise", True))
        scores[spec["name"]] = support(m)
        undefined_share[spec["name"]] = float((m == UNDEFINED).mean())
        for b in spec.get("draw_subsets", []):
            scores[f"{spec['name']}_b{b}"] = support(m, b)
    outcomes = {}
    for h in config["horizons"]:
        realised = realised_state(base, R[t:t + h], F[t:t + h])
        later = analyse(R[t + h - window:t + h], F[t + h - window:t + h], assets)
        outcomes[h] = [outcome(c, realised, later) for c in claims]
    date = panel.returns.index[t]
    rows = []
    for n, claim in enumerate(claims):
        row = {"date": date, "k": k, "t": t, "claim": claim.key, "kind": claim.kind,
               "family": claim.family, "level": claim.level, "target": claim.target}
        for name, values in scores.items():
            row[f"s_{name}"] = float(values[n])
        for h in config["horizons"]:
            row[f"y_{h}"] = outcomes[h][n]
        rows.append(row)
    meta = {"k": k, "t": t, "date": str(date.date()), "n_claims": len(claims),
            "rf_annual": base.rf, "seconds": time.perf_counter() - started,
            "undefined_share": undefined_share,
            "weights": {p: (None if w is None else [float(x) for x in w]) for p, w in base.weights.items()}}
    return rows, meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int, default=None, help="only the first N dates (smoke test)")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    panel = load_panel(config)
    idx = rebalance_indices(len(panel.returns), config["window"], config["step"], max(config["horizons"]))
    jobs = list(enumerate(idx))[: args.limit]
    out = RESULTS / config["name"]
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with Pool(args.workers, initializer=_init, initargs=(config,)) as pool:
        results = pool.starmap(run_date, jobs, chunksize=1)
    rows = [r for rs, _ in results for r in rs]
    metas = [m for _, m in results]
    frame = pd.DataFrame(rows)
    frame.to_parquet(out / "claims.parquet", index=False)
    (out / "dates.json").write_text(json.dumps(metas, indent=1) + "\n")
    summary = dict(config, n_dates=len(jobs), n_claims=len(frame), assets=list(panel.assets),
                   first_date=metas[0]["date"], last_date=metas[-1]["date"],
                   wall_seconds=round(time.time() - started, 1))
    (out / "config.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ("name", "n_dates", "n_claims", "first_date", "last_date", "wall_seconds")}))


if __name__ == "__main__":
    main()
