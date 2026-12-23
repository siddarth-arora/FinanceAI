"""Evaluate claim-validity scores from the walk-forward runs.

    python -m experiments.robust_claims.analyse_results

Protocol (fixed before looking at test-period results):

* Chronological split. Calibration claims are those whose longest outcome
  window (252 days) closes before the split date (2000-01-01); test claims are
  made on or after it. Calibration labels therefore never use test data.
* Scorers. GROUNDED states every in-sample-true claim (probability 1), the
  behaviour of a verifier that checks truth but not robustness. BASERATE is the
  calibration-period validity rate of the claim's group (family x level).
  Resampling scorers use raw support; each is also recalibrated with an
  isotonic map per group fitted on calibration claims only, so baselines and
  the proposed scorer receive identical treatment.
* Selective statement. For each group the threshold is the smallest calibrated
  score whose calibration-period precision is at least 0.90; claims below it are
  qualified rather than stated. Test precision and coverage are then reported.
* Inference. 95% intervals resample blocks of ceil(H / step) + 1 consecutive
  rebalance dates (circular moving-block bootstrap, 2,000 replicates), so dates
  whose outcome windows overlap stay together; Diebold-Mariano tests use
  per-date mean Brier losses with a Newey-West variance of the same lag.

Writes ``results/summary.json`` and LaTeX tables/figures for the paper.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from robust_claims.calibration import (Isotonic, auroc, brier, date_bootstrap, diebold_mariano, ece,
                                       log_loss, reliability, risk_coverage, selective)

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SPLIT = pd.Timestamp("2000-01-01")
H_MAIN = 126
TARGET_PRECISION = 0.90
GROUPS = [("allocation", "portfolio"), ("risk", "portfolio"), ("risk", "asset"),
          ("return", "portfolio"), ("return", "asset")]
GROUP_LABEL = {("allocation", "portfolio"): "Allocation", ("risk", "portfolio"): "Risk (portfolio)",
               ("risk", "asset"): "Risk (asset pairs)", ("return", "portfolio"): "Return (portfolio)",
               ("return", "asset"): "Return (asset pairs)"}


def load(name: str) -> tuple[pd.DataFrame, dict]:
    path = RESULTS / name
    frame = pd.read_parquet(path / "claims.parquet")
    config = json.loads((path / "config.json").read_text())
    return frame, config


def split(frame: pd.DataFrame, config: dict, split_date: pd.Timestamp = SPLIT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Calibration: outcome windows close before split_date. Test: claims made on/after it."""
    dates = pd.to_datetime(frame["date"])
    step_days = max(config["horizons"])
    # Index position of the split in trading days, from the per-date t values.
    t_split = frame.loc[dates >= split_date, "t"].min()
    calib = frame[(frame["t"] + step_days) <= t_split]
    test = frame[dates >= split_date]
    return calib, test


def group_of(frame: pd.DataFrame) -> pd.Series:
    return frame["family"] + "/" + frame["level"]


def fit_calibrators(calib: pd.DataFrame, col: str, ycol: str) -> dict[str, Isotonic]:
    out = {}
    g = group_of(calib)
    for name in g.unique():
        mask = (g == name) & (calib[ycol] >= 0)
        out[name] = Isotonic().fit(calib.loc[mask, col].to_numpy(), calib.loc[mask, ycol].to_numpy())
    return out


def apply_calibrators(frame: pd.DataFrame, col: str, calibrators: dict[str, Isotonic]) -> np.ndarray:
    g = group_of(frame).to_numpy()
    out = np.empty(len(frame))
    for name, iso in calibrators.items():
        mask = g == name
        out[mask] = iso.predict(frame.loc[mask, col].to_numpy())
    return out


def base_rates(calib: pd.DataFrame, frame: pd.DataFrame, ycol: str) -> np.ndarray:
    rates = calib[calib[ycol] >= 0].groupby(group_of(calib))[ycol].mean()
    return group_of(frame).map(rates).to_numpy(dtype=float)


def choose_thresholds(calib_scores: np.ndarray, calib: pd.DataFrame, ycol: str,
                      target: float = TARGET_PRECISION) -> dict[str, float]:
    """Smallest per-group threshold whose calibration precision reaches the target (inf if none)."""
    g = group_of(calib).to_numpy()
    y = calib[ycol].to_numpy()
    out = {}
    for name in np.unique(g):
        mask = (g == name) & (y >= 0)
        s, yy = calib_scores[mask], y[mask]
        best = math.inf
        for tau in np.unique(s)[::-1]:
            stated = s >= tau
            if yy[stated].mean() >= target:
                best = float(tau)
            else:
                break
        out[name] = best
    return out


def metrics(s: np.ndarray, y: np.ndarray) -> dict:
    return {"n": int(len(y)), "valid_rate": float(y.mean()), "mean_score": float(s.mean()),
            "brier": brier(s, y), "log_loss": log_loss(s, y), "ece": ece(s, y),
            "auroc": auroc(s, y), "aurc": risk_coverage(s, y)[2]}


def score_table(frame: pd.DataFrame, config: dict, schemes: list[str], h: int) -> dict:
    """All scorers (raw and recalibrated) on the test split for horizon h."""
    ycol = f"y_{h}"
    calib, test = split(frame, config)
    calib = calib[calib[ycol] >= 0]
    test = test[test[ycol] >= 0].copy()
    y = test[ycol].to_numpy()
    scores: dict[str, np.ndarray] = {"GROUNDED": np.ones(len(test)), "BASERATE": base_rates(calib, test, ycol)}
    calib_scores: dict[str, np.ndarray] = {"GROUNDED": np.ones(len(calib)), "BASERATE": base_rates(calib, calib, ycol)}
    for name in schemes:
        col = f"s_{name}"
        scores[f"{name}"] = test[col].to_numpy()
        calibrators = fit_calibrators(calib, col, ycol)
        scores[f"{name}+ISO"] = apply_calibrators(test, col, calibrators)
        calib_scores[f"{name}+ISO"] = apply_calibrators(calib, col, calibrators)
    out = {"n_test": int(len(test)), "n_calib": int(len(calib)),
           "test_dates": int(test["k"].nunique()), "calib_dates": int(calib["k"].nunique()),
           "pooled": {}, "groups": {}, "selective": {}, "inference": {}}
    g = group_of(test).to_numpy()
    for name, s in scores.items():
        out["pooled"][name] = metrics(s, y)
        out["groups"][name] = {gname: metrics(s[g == gname], y[g == gname]) for gname in np.unique(g)}
    # Selective statement with thresholds fixed on the calibration split.
    for name in [k for k in scores if k.endswith("+ISO") or k == "BASERATE"]:
        thr = choose_thresholds(calib_scores[name], calib, ycol)
        stated = np.zeros(len(test), bool)
        for gname, tau in thr.items():
            stated |= (g == gname) & (scores[name] >= tau)
        per_group = {}
        for gname in np.unique(g):
            m = g == gname
            tau = thr.get(gname)
            per_group[gname] = {"tau": None if tau is None or math.isinf(tau) else tau, "coverage": float(stated[m].mean()),
                                "precision": float(y[m & stated].mean()) if (m & stated).any() else None,
                                "valid_rate": float(y[m].mean())}
        out["selective"][name] = {"coverage": float(stated.mean()),
                                  "precision": float(y[stated].mean()) if stated.any() else None,
                                  "withheld_valid_rate": float(y[~stated].mean()) if (~stated).any() else None,
                                  "groups": per_group}
    # Inference: proposed vs baselines (Brier, per-date series).
    lag = math.ceil(h / config["step"]) + 1
    dates = test["k"].to_numpy()
    proposed = "SB21+ISO" if "SB21+ISO" in scores else None
    if proposed:
        for other in [k for k in scores if k != proposed]:
            la = (scores[proposed] - y) ** 2
            lb = (scores[other] - y) ** 2
            frame_l = pd.DataFrame({"k": dates, "a": la, "b": lb}).groupby("k").mean()
            dm = diebold_mariano(frame_l["a"].to_numpy(), frame_l["b"].to_numpy(), lag)
            ci = date_bootstrap(dates, lambda idx: float(np.mean(la[idx] - lb[idx])), reps=2000, block=lag)
            out["inference"][other] = {"brier_diff": float(np.mean(la - lb)), "ci95": ci, "dm": dm}
            if other in ("BASERATE", "HALVES+ISO", "GROUNDED"):
                ra = auroc(scores[proposed], y)
                rb = auroc(scores[other], y)
                diff_ci = date_bootstrap(dates, lambda idx: auroc(scores[proposed][idx], y[idx])
                                         - auroc(scores[other][idx], y[idx]), reps=500, seed=1,
                                         block=lag)
                out["inference"][other]["auroc_diff"] = float(ra - rb) if not np.isnan(rb) else None
                out["inference"][other]["auroc_diff_ci95"] = diff_ci
    out["_scores"] = scores  # removed before JSON export
    out["_test"] = test
    return out


def strip_private(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def kind_table(frame: pd.DataFrame, config: dict, h: int, col: str = "s_SB21") -> list[dict]:
    ycol = f"y_{h}"
    calib, test = split(frame, config)
    test = test[test[ycol] >= 0]
    rows = []
    for kind, sub in test.groupby("kind"):
        rows.append({"kind": kind, "family": sub["family"].iloc[0], "n": int(len(sub)),
                     "mean_support": float(sub[col].mean()), "valid_rate": float(sub[ycol].mean()),
                     "auroc": auroc(sub[col].to_numpy(), sub[ycol].to_numpy())})
    return rows


def main() -> None:
    from experiments.robust_claims import figures

    summary: dict = {"split": str(SPLIT.date()), "h_main": H_MAIN, "target_precision": TARGET_PRECISION}
    main_frame, main_cfg = load("ff10_main")
    schemes = ["SB21", "SB5", "SB63", "IID", "GAUSS", "SB21FIX", "HALVES"]
    main_tab = score_table(main_frame, main_cfg, schemes, H_MAIN)
    summary["ff10_main"] = {"config": {k: main_cfg[k] for k in ("n_dates", "n_claims", "first_date", "last_date",
                                                                "window", "draws", "assets")},
                            "h126": strip_private(main_tab)}
    summary["ff10_main"]["kinds_h126"] = kind_table(main_frame, main_cfg, H_MAIN)
    summary["ff10_main"]["horizons"] = {}
    for h in main_cfg["horizons"]:
        tab = main_tab if h == H_MAIN else score_table(main_frame, main_cfg, ["SB21", "HALVES"], h)
        keep = ("GROUNDED", "BASERATE", "SB21", "SB21+ISO", "HALVES+ISO")
        summary["ff10_main"]["horizons"][h] = {
            "pooled": {k: tab["pooled"][k] for k in keep},
            "selective": {k: tab["selective"][k] for k in ("SB21+ISO", "BASERATE", "HALVES+ISO")},
            "inference": {k: tab["inference"][k] for k in ("GROUNDED", "BASERATE", "HALVES+ISO")}}
    # Number of resamples: leading-row subsets of the same 200 draws.
    draws = {}
    sub_frame = main_frame.copy()
    for b in (10, 25, 50, 100, 200):
        col = "SB21" if b == 200 else f"SB21_b{b}"
        if b != 200:
            sub_frame[f"s_B{b}"] = sub_frame[f"s_{col}"]
        else:
            sub_frame["s_B200"] = sub_frame["s_SB21"]
    tab_b = score_table(sub_frame, main_cfg, [f"B{b}" for b in (10, 25, 50, 100, 200)], H_MAIN)
    for b in (10, 25, 50, 100, 200):
        draws[b] = {"raw_auroc": tab_b["pooled"][f"B{b}"]["auroc"], "iso_brier": tab_b["pooled"][f"B{b}+ISO"]["brier"],
                    "iso_auroc": tab_b["pooled"][f"B{b}+ISO"]["auroc"]}
    summary["ff10_main"]["draws"] = draws
    summary["ff10_main"]["subperiods"] = subperiods(main_tab)
    summary["ff10_main"]["headline"] = headline(main_tab)
    summary["ff10_main"]["exploratory_hybrid"] = hybrid(main_frame, main_cfg)
    from experiments.robust_claims.llm_study import journal_case
    summary["journal_failure_case"] = journal_case()
    # Robustness runs.
    for name in ("ff10_w252", "ff30_robust"):
        frame, cfg = load(name)
        tab = score_table(frame, cfg, ["SB21", "HALVES"], H_MAIN)
        summary[name] = {"config": {k: cfg[k] for k in ("n_dates", "n_claims", "first_date", "last_date", "window",
                                                        "draws")},
                         "h126": {"n_test": tab["n_test"], "test_dates": tab["test_dates"],
                                  "pooled": tab["pooled"], "groups": tab["groups"], "selective": tab["selective"],
                                  "inference": tab["inference"]}}
    # Case study on the system dataset: calibrators transferred from ff10 calibration period.
    sys_frame, sys_cfg = load("system10")
    summary["system10"] = system_case(sys_frame, sys_cfg, main_frame, main_cfg)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1, default=_json) + "\n")
    figures.make_all(main_frame, main_cfg, main_tab, summary)
    print(json.dumps(summary["ff10_main"]["h126"]["pooled"]["SB21+ISO"], indent=1))


HEADLINE_KINDS = ("largest_holding", "largest_risk_contributor", "less_volatile", "higher_return", "higher_sharpe")


def subperiods(tab: dict) -> dict:
    """Brier of the proposed scorer vs the base rate in three test subperiods."""
    test, scores = tab["_test"], tab["_scores"]
    y = test[f"y_{H_MAIN}"].to_numpy()
    years = pd.to_datetime(test["date"]).dt.year.to_numpy()
    out = {}
    for lo, hi in ((2000, 2009), (2010, 2019), (2020, 2026)):
        m = (years >= lo) & (years <= hi)
        out[f"{lo}-{hi}"] = {"n": int(m.sum()), "valid_rate": float(y[m].mean()),
                             **{k: brier(scores[k][m], y[m]) for k in ("GROUNDED", "BASERATE", "SB21+ISO", "HALVES+ISO")},
                             "auroc_SB21+ISO": auroc(scores["SB21+ISO"][m], y[m])}
    return out


def headline(tab: dict) -> dict:
    """Portfolio-level superlatives and comparisons: the claims an explanation leads with."""
    test, scores = tab["_test"], tab["_scores"]
    y = test[f"y_{H_MAIN}"].to_numpy()
    m = test["kind"].isin(HEADLINE_KINDS).to_numpy()
    sel = scores["SB21+ISO"]
    return {"n": int(m.sum()), "valid_rate": float(y[m].mean()),
            "brier": {k: brier(scores[k][m], y[m]) for k in ("GROUNDED", "BASERATE", "SB21+ISO")},
            "auroc_SB21": auroc(scores["SB21"][m], y[m]),
            "ms_beats_ew_sharpe": {
                "n": int((test["claim"] == "higher_sharpe(MS,EW)").sum()),
                "valid_rate": float(y[(test["claim"] == "higher_sharpe(MS,EW)").to_numpy()].mean()),
                "mean_support": float(test.loc[test["claim"] == "higher_sharpe(MS,EW)", "s_SB21"].mean()),
                "mean_calibrated": float(sel[(test["claim"] == "higher_sharpe(MS,EW)").to_numpy()].mean())}}


def hybrid(frame: pd.DataFrame, config: dict) -> dict:
    """EXPLORATORY (specified after seeing results): re-optimise for persistence targets,
    keep weights fixed for realisation targets, then recalibrate as usual."""
    f = frame.copy()
    f["s_HYBRID"] = np.where(f["target"] == "persistence", f["s_SB21"], f["s_SB21FIX"])
    tab = score_table(f, config, ["SB21", "HYBRID"], H_MAIN)
    return {"note": "post hoc; not part of the pre-specified comparison",
            "pooled": {k: tab["pooled"][k] for k in ("SB21+ISO", "HYBRID+ISO")},
            "groups": {k: tab["groups"][k] for k in ("SB21+ISO", "HYBRID+ISO")},
            "selective": {k: tab["selective"][k] for k in ("SB21+ISO", "HYBRID+ISO")}}


def system_case(frame: pd.DataFrame, cfg: dict, ref: pd.DataFrame, ref_cfg: dict) -> dict:
    """Ten-stock system data: descriptive statistics and transferred calibration (no refitting)."""
    out = {"config": {k: cfg[k] for k in ("n_dates", "n_claims", "first_date", "last_date", "window", "draws")}}
    ref_calib, _ = split(ref, ref_cfg)
    for h in cfg["horizons"]:
        ycol = f"y_{h}"
        f = frame[frame[ycol] >= 0]
        y = f[ycol].to_numpy()
        calibrators = fit_calibrators(ref_calib[ref_calib[ycol] >= 0], "s_SB21", ycol)
        iso = apply_calibrators(f, "s_SB21", calibrators)
        g = group_of(f).to_numpy()
        res = {"n": int(len(f)), "dates": int(f["k"].nunique()), "pooled": {
            "GROUNDED": metrics(np.ones(len(f)), y), "SB21": metrics(f["s_SB21"].to_numpy(), y),
            "SB21+ISO(ff10)": metrics(iso, y), "HALVES": metrics(f["s_HALVES"].to_numpy(), y),
            "SB21FIX": metrics(f["s_SB21FIX"].to_numpy(), y)},
            "groups": {gname: {"n": int((g == gname).sum()), "valid_rate": float(y[g == gname].mean()),
                               "mean_support": float(f["s_SB21"].to_numpy()[g == gname].mean())}
                       for gname in np.unique(g)}}
        out[f"h{h}"] = res
    return out


def _json(value):
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, float) and math.isinf(value):
        return "inf"
    raise TypeError(type(value))


if __name__ == "__main__":
    main()
