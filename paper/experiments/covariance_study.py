"""Covariance-estimation study: risk calibration of alternative Sigma estimators.

Two phases, run in order from the repository root (virtual environment active):

    python paper/experiments/covariance_study.py --phase validate
    python paper/experiments/covariance_study.py --phase test

`validate` uses only rebalances in the validation years and freezes every
choice (EWMA lambda, blend look-back K, best constant alpha) in
paper/results/covariance_study_validation.json. `test` refuses to run without
that file, never re-tunes, and evaluates the 2024-2025 test rebalances once.

Expected returns (mu) are the baseline historical arithmetic means of the same
window; this study changes only the covariance input. Nothing in src/ is
modified. Offline, deterministic, frozen Parquet only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time

import numpy as np
import pandas as pd

from common import (FIG_DIR, INK_2, MUTED, RES_DIR, SERIES, assert_valid_cov, diebold_mariano,
                    effective_n, ewma_cov, ledoit_wolf_cc_cov, ledoit_wolf_cov, lw_variance_test,
                    perf_stats, qlike, sample_cov, set_style, stationary_bootstrap_indices)
from portfolio_experiments import apply_costs, build_payload, simulate

from src.config import RISK_FREE_RATE, TRADING_DAYS
from src.data_loader import load_stock_prices
from src.optimizer import optimize_global_minimum_variance
from src.portfolio import validate_weights
from src.returns import calculate_daily_returns
from agent.profiles import select_profiles

RF = RISK_FREE_RATE
TD = TRADING_DAYS
HOLD = 21                       # rebalance every 21 trading days, hold 21 days
GRID_START = 252                # grid 252 + 21k contains the existing study's 504 + 21k
WARMUP_FLOOR = 252              # minimum estimation window for blend warm-up scoring
LAMBDAS = (0.94, 0.96, 0.97, 0.98, 0.99)
ALPHAS = tuple(round(a, 1) for a in np.arange(0, 1.0001, 0.1))
KS = (6, 12)
DEFAULT_ALPHA = 0.5             # only when no scored history exists yet (see choose_alpha)
COST_BPS = (0, 10, 25, 50)
BOOT_DRAWS = 5000
BLOCK_MEAN = 21                 # = BLOCK_MEAN in portfolio_experiments.py
SEED = 7
TEST_YEARS = (2024, 2025)
SETTINGS = {
    "primary": {"window": 504, "validation_years": (2023,)},
    "robustness": {"window": 252, "validation_years": (2022, 2023)},
}
VALIDATION_FILE = RES_DIR / "covariance_study_validation.json"
RESULT_FILE = RES_DIR / "covariance_study.json"


# --------------------------------------------------------------------------
# Estimation (everything here sees only r[:t])
# --------------------------------------------------------------------------

def window_length(t: int, window: int) -> int:
    """Estimation length at grid date t: the full window, or for blend warm-up
    dates with less history, all available days (never fewer than 252)."""
    w = min(window, t)
    assert w >= WARMUP_FLOOR, f"window {w} below floor at t={t}"
    return w


def base_estimates(r: np.ndarray, t: int, window: int) -> dict:
    """Daily covariance estimates from returns strictly before index t."""
    win = r[t - window_length(t, window):t]
    out = {"sample": sample_cov(win)}
    out["lw_identity"], lw_id_delta = ledoit_wolf_cov(win)
    out["lw_cc"], lw_cc_delta = ledoit_wolf_cc_cov(win)
    for lam in LAMBDAS:
        out[f"ewma_{lam:.2f}"] = ewma_cov(win, lam)
    for name, cov in out.items():
        assert_valid_cov(cov, f"{name} @ t={t}")
    return {"covs": out, "lw_identity_delta": lw_id_delta, "lw_cc_delta": lw_cc_delta,
            "mu": win.mean(axis=0) * TD, "n_obs": len(win)}


def blend_cov(ewma: np.ndarray, lw_cc: np.ndarray, alpha: float) -> np.ndarray:
    return assert_valid_cov(alpha * ewma + (1 - alpha) * lw_cc, f"blend alpha={alpha}")


def gmv_weights(cov_daily: np.ndarray) -> np.ndarray:
    w = optimize_global_minimum_variance(cov_daily * TD).x
    return validate_weights(w, cov_daily.shape[0])


def realised_var(r: np.ndarray, t: int, w: np.ndarray) -> float:
    """Variance (ddof=1) of the fixed-weight portfolio's daily returns over the
    hold starting at t. The final hold may be shorter than 21 days."""
    rp = r[t:t + HOLD] @ w
    assert len(rp) >= 10, f"hold at t={t} too short ({len(rp)} days)"
    return float(rp.var(ddof=1))


def score(r: np.ndarray, t: int, cov: np.ndarray, w: np.ndarray) -> dict:
    h = float(w @ cov @ w)
    r2 = realised_var(r, t, w)
    return {"h": h, "r2": r2, "qlike": float(qlike(r2, h)), "vol_ratio": float(np.sqrt(h / r2))}


def choose_alpha(history: dict[int, np.ndarray], t: int, k: int) -> tuple[float, int]:
    """Alpha minimising mean QLIKE over the last k scored rebalances s with
    s + HOLD <= t (their realised hold is complete before t). Ties go to the
    smaller alpha. With no scored history, DEFAULT_ALPHA is returned."""
    usable = sorted(s for s in history if s + HOLD <= t)[-k:]
    if not usable:
        return DEFAULT_ALPHA, 0
    mean_loss = np.mean([history[s] for s in usable], axis=0)
    return float(ALPHAS[int(np.argmin(mean_loss))]), len(usable)


def medium_weights(mu: np.ndarray, cov_daily: np.ndarray, tickers, dates, t: int, n_obs: int):
    """Medium profile from the baseline frontier under this Sigma. Returns None
    if the baseline refuses an unverified frontier point (caller carries over)."""
    try:
        payload = build_payload(mu, cov_daily * TD, tickers, dates[t - n_obs].date(),
                                dates[t - 1].date())
        prof = select_profiles(payload)["medium"]
    except RuntimeError:
        return None
    return validate_weights(np.array([prof.weights[k] for k in tickers]), len(tickers))


# --------------------------------------------------------------------------
# Phase helpers
# --------------------------------------------------------------------------

def load_returns():
    returns = calculate_daily_returns(load_stock_prices())
    return returns.to_numpy(), returns.index, list(returns.columns)


def grid_dates(n: int) -> list[int]:
    grid = list(range(GRID_START, n, HOLD))
    assert 504 in grid, "grid must contain the existing study's first trade"
    return grid


def split(grid, dates, years) -> list[int]:
    return [t for t in grid if dates[t].year in years]


def git_commit() -> dict:
    def run(*cmd):
        return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout.strip()
    return {"commit": run("git", "rev-parse", "HEAD"),
            "branch": run("git", "rev-parse", "--abbrev-ref", "HEAD"),
            "dirty_files": [l for l in run("git", "status", "--porcelain").splitlines() if l]}


def config_dict() -> dict:
    return {"hold_days": HOLD, "grid_start_index": GRID_START, "warmup_floor": WARMUP_FLOOR,
            "lambdas": LAMBDAS, "alphas": ALPHAS, "ks": KS, "default_alpha": DEFAULT_ALPHA,
            "cost_bps": COST_BPS, "bootstrap_draws": BOOT_DRAWS, "bootstrap_mean_block": BLOCK_MEAN,
            "seed": SEED, "risk_free_rate": RF, "trading_days": TD, "test_years": TEST_YEARS,
            "settings": SETTINGS}


def candidate_history(r, dates_upto, window, lam, cache):
    """Per-date QLIKE of GMV under each blend candidate alpha (for alpha choice)."""
    hist, per_alpha = {}, {}
    for t in dates_upto:
        est = cache[t]
        losses, ws = [], []
        for a in ALPHAS:
            cov = blend_cov(est["covs"][f"ewma_{lam:.2f}"], est["covs"]["lw_cc"], a)
            w = gmv_weights(cov)
            losses.append(score(r, t, cov, w)["qlike"])
            ws.append(w)
        hist[t] = np.array(losses)
        per_alpha[t] = ws
    return hist, per_alpha


# --------------------------------------------------------------------------
# Phase 1: validation
# --------------------------------------------------------------------------

def run_validation() -> None:
    r, dates, tickers = load_returns()
    grid = grid_dates(len(r))
    out = {"config": config_dict(), "git": git_commit(), "settings": {}}
    for name, s in SETTINGS.items():
        window = s["window"]
        val = split(grid, dates, s["validation_years"])
        upto = [t for t in grid if t <= val[-1]]
        cache = {t: base_estimates(r, t, window) for t in upto}

        # 1. EWMA lambda by mean GMV QLIKE on validation rebalances.
        base_names = ["sample", "lw_identity", "lw_cc"] + [f"ewma_{l:.2f}" for l in LAMBDAS]
        val_qlike = {}
        for est in base_names:
            val_qlike[est] = float(np.mean([
                score(r, t, cache[t]["covs"][est], gmv_weights(cache[t]["covs"][est]))["qlike"]
                for t in val]))
        lam_star = min(LAMBDAS, key=lambda l: (val_qlike[f"ewma_{l:.2f}"], l))

        # 2. Blend: K and best constant alpha, given lambda*.
        hist, _ = candidate_history(r, upto, window, lam_star, cache)
        k_scores, alpha_paths = {}, {}
        for k in KS:
            path = [choose_alpha(hist, t, k) for t in val]
            alpha_paths[str(k)] = [{"date": str(dates[t].date()), "alpha": a, "n_history": nh}
                                   for t, (a, nh) in zip(val, path)]
            k_scores[str(k)] = float(np.mean([hist[t][ALPHAS.index(a)] for t, (a, _) in zip(val, path)]))
        k_star = min(KS, key=lambda k: (k_scores[str(k)], k))
        const_scores = {str(a): float(np.mean([hist[t][i] for t in val])) for i, a in enumerate(ALPHAS)}
        alpha_const = min(ALPHAS, key=lambda a: (const_scores[str(a)], a))

        warmup = [t for t in upto if window_length(t, window) < window]
        out["settings"][name] = {
            "window": window,
            "validation_rebalances": [str(dates[t].date()) for t in val],
            "validation_last_hold_end": str(dates[min(val[-1] + HOLD, len(r)) - 1].date()),
            "warmup_truncated_dates": [str(dates[t].date()) for t in warmup],
            "warmup_window_lengths": [window_length(t, window) for t in warmup],
            "validation_mean_gmv_qlike": val_qlike,
            "chosen": {"ewma_lambda": lam_star, "blend_k": k_star, "blend_alpha_constant": alpha_const},
            "blend_k_scores": k_scores, "blend_constant_alpha_scores": const_scores,
            "blend_alpha_paths": alpha_paths,
        }
        print(f"[{name}] lambda*={lam_star} K*={k_star} alpha_const*={alpha_const}")
        print("  val QLIKE:", {k: round(v, 4) for k, v in val_qlike.items()})
        print("  K:", {k: round(v, 4) for k, v in k_scores.items()},
              " const alpha:", {k: round(v, 4) for k, v in const_scores.items()})
    VALIDATION_FILE.write_text(json.dumps(out, indent=2))
    print(f"wrote {VALIDATION_FILE.relative_to(RES_DIR.parents[1])}")


# --------------------------------------------------------------------------
# Phase 2: test (run once with frozen choices)
# --------------------------------------------------------------------------

def bootstrap_ci(x: np.ndarray, idx: np.ndarray) -> dict:
    xb = x[idx]
    vol = xb.std(axis=1, ddof=1) * np.sqrt(TD)
    ret = xb.mean(axis=1) * TD
    sharpe = (ret - RF) / vol
    return {"ann_vol_ci95": np.percentile(vol, [2.5, 97.5]).tolist(),
            "sharpe_ci95": np.percentile(sharpe, [2.5, 97.5]).tolist()}


def calibration(rows: list[dict]) -> dict:
    q = np.array([x["qlike"] for x in rows])
    vr = np.array([x["vol_ratio"] for x in rows])
    return {"qlike_mean": float(q.mean()), "qlike_median": float(np.median(q)),
            "pred_over_realised_vol_mean": float(vr.mean()),
            "pred_over_realised_vol_median": float(np.median(vr)),
            "share_dates_underpredicted": float((vr < 1).mean()), "n_dates": len(rows)}


def run_test() -> None:
    if not VALIDATION_FILE.exists():
        raise SystemExit("Run --phase validate first; the test phase never tunes.")
    frozen_bytes = VALIDATION_FILE.read_bytes()
    frozen = json.loads(frozen_bytes)
    assert frozen["config"] == json.loads(json.dumps(config_dict())), \
        "config changed since validation; re-run validation instead of editing choices"

    r, dates, tickers = load_returns()
    grid = grid_dates(len(r))
    n_assets = len(tickers)
    ew = np.full(n_assets, 1 / n_assets)
    test = split(grid, dates, TEST_YEARS)
    out = {"config": config_dict(), "git": git_commit(),
           "validation_file_sha256": hashlib.sha256(frozen_bytes).hexdigest(),
           "test_rebalances": [str(dates[t].date()) for t in test],
           "test_days": int(len(r) - test[0]), "settings": {}}
    figs = {}
    for name, s in SETTINGS.items():
        tic = time.perf_counter()
        window = s["window"]
        ch = frozen["settings"][name]["chosen"]
        lam, k_star, a_const = ch["ewma_lambda"], ch["blend_k"], ch["blend_alpha_constant"]
        val = split(grid, dates, s["validation_years"])
        upto = [t for t in grid if t <= test[-1]]
        live = val + test                     # dates with portfolios (val kept for drift/turnover)
        cache = {t: base_estimates(r, t, window) for t in upto}
        hist, cand_w = candidate_history(r, upto, window, lam, cache)

        ew_key = f"ewma_{lam:.2f}"
        estimators = ["sample", "lw_identity", "lw_cc", "ewma_0.94"]
        if ew_key != "ewma_0.94":
            estimators.append(ew_key)
        estimators += ["blend_adaptive", "blend_alpha_0", "blend_alpha_1", "blend_alpha_const",
                       "average_1to4"]

        per_date = {t: {} for t in live}
        alpha_log = []
        for t in live:
            covs = cache[t]["covs"]
            a_t, n_hist = choose_alpha(hist, t, k_star)
            alpha_log.append({"date": str(dates[t].date()), "alpha": a_t, "n_history": n_hist})
            sig = {e: covs[e] for e in ("sample", "lw_identity", "lw_cc", "ewma_0.94", ew_key)}
            sig["blend_adaptive"] = blend_cov(covs[ew_key], covs["lw_cc"], a_t)
            sig["blend_alpha_0"] = blend_cov(covs[ew_key], covs["lw_cc"], 0.0)
            sig["blend_alpha_1"] = blend_cov(covs[ew_key], covs["lw_cc"], 1.0)
            sig["blend_alpha_const"] = blend_cov(covs[ew_key], covs["lw_cc"], a_const)
            sig["average_1to4"] = assert_valid_cov(
                (covs["sample"] + covs["lw_identity"] + covs["lw_cc"] + covs[ew_key]) / 4, "avg")
            for e in estimators:
                per_date[t][e] = {"cov": sig[e], "gmv": gmv_weights(sig[e])}
            # The adaptive blend's GMV must equal the scored candidate it was chosen from.
            assert np.allclose(per_date[t]["blend_adaptive"]["gmv"], cand_w[t][ALPHAS.index(a_t)])

        # Medium profile under each Sigma (carry previous on baseline refusal).
        med_failures = {e: [] for e in estimators}
        for e in estimators:
            prev = None
            for t in live:
                w = medium_weights(cache[t]["mu"], per_date[t][e]["cov"], tickers, dates, t,
                                   cache[t]["n_obs"])
                if w is None:
                    med_failures[e].append(str(dates[t].date()))
                    w = prev if prev is not None else per_date[t][e]["gmv"]
                per_date[t][e]["medium"] = w
                prev = w

        # Scores per date / portfolio.
        ports = ("gmv", "ew", "medium")
        scores = {e: {p: {} for p in ports} for e in estimators}
        for t in live:
            for e in estimators:
                cov = per_date[t][e]["cov"]
                for p in ports:
                    w = ew if p == "ew" else per_date[t][e][p]
                    scores[e][p][t] = score(r, t, cov, w)

        # Bootstrap index matrices (shared across estimators => paired comparisons).
        rng = np.random.default_rng(SEED)
        spans = {"test": (test[0], len(r))}
        for y in TEST_YEARS:
            ys = [i for i in range(test[0], len(r)) if dates[i].year == y]
            spans[str(y)] = (ys[0], ys[-1] + 1)
        idx = {k: stationary_bootstrap_indices(b - a, BOOT_DRAWS, BLOCK_MEAN, rng)
               for k, (a, b) in spans.items()}

        # Simulate from the first validation rebalance; report the test slice only.
        sims = {}
        for e in estimators:
            for p in ("gmv", "medium"):
                gross, turn = simulate(r, live, [per_date[t][e][p] for t in live])
                sims[(e, p)] = (gross, turn)
        ew_gross, _ = simulate(r, live, [ew for _ in live])
        off = test[0] - live[0]
        tpos = [live.index(t) for t in test]

        def slice_(x, span):
            a, b = spans[span]
            return x[off + (a - test[0]): off + (b - test[0])]

        def dates_in(span):
            return [t for t in test if str(dates[t].year) == span] if span != "test" else test

        table = {}
        for e in estimators:
            table[e] = {}
            for p in ports:
                row = {"calibration": {sp: calibration([scores[e][p][t] for t in dates_in(sp)])
                                       for sp in spans}}
                if e != "sample":
                    row["dm_qlike_vs_sample"] = diebold_mariano(
                        [scores[e][p][t]["qlike"] for t in test],
                        [scores["sample"][p][t]["qlike"] for t in test])
                if p != "ew":
                    gross, turn = sims[(e, p)]
                    W = np.array([per_date[t][e][p] for t in test])
                    tt = turn[tpos]
                    perf = {}
                    for sp in spans:
                        g = slice_(gross, sp)
                        st = perf_stats(g, RF)
                        st.update(bootstrap_ci(g, idx[sp]))
                        for bps in COST_BPS[1:]:
                            net = slice_(apply_costs(gross, turn, bps), sp)
                            ns = perf_stats(net, RF)
                            st[f"ann_return_net_{bps}bps"] = ns["ann_return"]
                            st[f"sharpe_net_{bps}bps"] = ns["sharpe"]
                        if e != "sample":
                            st["lw_var_test_vs_sample"] = lw_variance_test(
                                g, slice_(sims[("sample", p)][0], sp), idx[sp])
                        perf[sp] = st
                    row["performance"] = perf
                    row["avg_turnover"] = float(tt.mean())
                    row["annual_turnover"] = float(tt.sum() / (out["test_days"] / TD))
                    row["avg_effective_n"] = float(np.mean([effective_n(w) for w in W]))
                    row["target_weight_change_l1"] = float(np.abs(np.diff(W, axis=0)).sum(axis=1).mean())
                    row["avg_max_weight"] = float(W.max(axis=1).mean())
                table[e][p] = row
        # Ablation identities (alpha = 0 / 1 reproduce their components exactly).
        for t in live:
            assert np.allclose(per_date[t]["blend_alpha_0"]["cov"], per_date[t]["lw_cc"]["cov"])
            assert np.allclose(per_date[t]["blend_alpha_1"]["cov"], per_date[t][ew_key]["cov"])

        ew_perf = {}
        for sp in spans:
            g = slice_(ew_gross, sp)
            ew_perf[sp] = perf_stats(g, RF) | bootstrap_ci(g, idx[sp])

        out["settings"][name] = {
            "window": window, "chosen_on_validation": ch, "estimators": estimators,
            "medium_frontier_failures": med_failures, "equal_weight_performance": ew_perf,
            "results": table,
            "per_date": [{
                "date": str(dates[t].date()), "period": "test" if t in test else "validation",
                "n_obs": cache[t]["n_obs"],
                "lw_identity_delta": cache[t]["lw_identity_delta"],
                "lw_cc_delta": cache[t]["lw_cc_delta"],
                "blend_alpha": al["alpha"], "blend_n_history": al["n_history"],
                "gmv": {e: {"pred_vol": float(np.sqrt(scores[e]["gmv"][t]["h"] * TD)),
                            "realised_vol": float(np.sqrt(scores[e]["gmv"][t]["r2"] * TD)),
                            "qlike": scores[e]["gmv"][t]["qlike"]} for e in estimators},
            } for t, al in zip(live, alpha_log)],
            "elapsed_s": time.perf_counter() - tic,
        }
        figs[name] = out["settings"][name]
        print(f"[{name}] done in {time.perf_counter() - tic:.1f}s")

    RESULT_FILE.write_text(json.dumps(out, indent=2, default=float))
    print(f"wrote {RESULT_FILE.relative_to(RES_DIR.parents[1])}")
    make_figures(out)


# --------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------

LABELS = {"sample": "Sample", "lw_identity": "LW identity", "lw_cc": "LW const-corr",
          "ewma_0.94": "EWMA 0.94", "blend_adaptive": "Adaptive blend",
          "blend_alpha_const": "Constant blend", "average_1to4": "Average 1-4"}
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]


def label(e: str) -> str:
    return LABELS.get(e, e.replace("ewma_", "EWMA "))


def make_figures(out: dict) -> None:
    set_style()
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    prim = out["settings"]["primary"]
    lam_key = f"ewma_{prim['chosen_on_validation']['ewma_lambda']:.2f}"
    show = ["sample", "lw_identity", "lw_cc", lam_key, "blend_adaptive", "average_1to4"]
    show = list(dict.fromkeys(show))
    pdx = [x for x in prim["per_date"]]
    d = pd.to_datetime([x["date"] for x in pdx])
    test_start = pd.to_datetime(out["test_rebalances"][0])

    # (a) predicted vs realised GMV volatility, small multiples.
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.2), sharex=True, sharey=True)
    for ax, e in zip(axes.ravel(), show):
        pv = [x["gmv"][e]["pred_vol"] * 100 for x in pdx]
        rv = [x["gmv"][e]["realised_vol"] * 100 for x in pdx]
        ax.axvspan(d[0], test_start, color="#f1f0ec", lw=0)
        ax.plot(d, pv, color=SERIES[0], lw=1.6, label="Predicted")
        ax.plot(d, rv, color=SERIES[1], lw=0, marker="o", ms=3, label="Realised (next 21 days)")
        ax.set_title(label(e), loc="left")
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for ax in axes[:, 0]:
        ax.set_ylabel("GMV vol, annualised (%)")
    for ax in axes[1]:
        ax.annotate("validation", (d[0], 0.97), xycoords=("data", "axes fraction"),
                    fontsize=7, color=MUTED, va="top")
    handles, labels_ = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels_, frameon=False, loc="lower center", ncols=2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    for ext in ("pdf", "png"):
        fig.savefig(FIG_DIR / f"cov_study_pred_vs_realised.{ext}")
    plt.close(fig)

    # (b) alpha_t over time for the adaptive blend (both windows).
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    for i, (name, lab) in enumerate((("primary", "504-day window"), ("robustness", "252-day window"))):
        st = out["settings"][name]
        dd = pd.to_datetime([x["date"] for x in st["per_date"]])
        al = [x["blend_alpha"] for x in st["per_date"]]
        k = st["chosen_on_validation"]["blend_k"]
        ax.step(dd, al, where="post", color=SERIES[i], marker=MARKERS[i], ms=3,
                label=f"{lab} (K = {k})")
    ax.axvline(test_start, color=MUTED, lw=0.8, ls="--")
    ax.annotate("test →", (test_start, 1.02), xycoords=("data", "axes fraction"),
                fontsize=7, color=INK_2)
    ax.set_ylim(-0.05, 1.05)
    ax.set_ylabel(r"$\alpha_t$ (weight on EWMA)")
    ax.legend(frameon=False, loc="lower left", ncols=2)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(FIG_DIR / f"cov_study_blend_alpha.{ext}")
    plt.close(fig)

    # (c) turnover vs realised vol, test period, primary window.
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    # alpha = 0 / 1 ablations are LW-cc / EWMA(lambda*) exactly; the constant blend
    # equals one of them too when validation picked alpha* in {0, 1}.
    a_const = prim["chosen_on_validation"]["blend_alpha_constant"]
    drop = {"blend_alpha_0", "blend_alpha_1"} | ({"blend_alpha_const"} if a_const in (0.0, 1.0) else set())
    ests = [e for e in prim["estimators"] if e not in drop]
    for i, e in enumerate(ests):
        name_ = label(e)
        if e == lam_key and a_const == 1.0:
            name_ += r" (= constant blend, $\alpha^*$ = 1)"
        if e == "lw_cc" and a_const == 0.0:
            name_ += r" (= constant blend, $\alpha^*$ = 0)"
        row = prim["results"][e]["gmv"]
        x, y = row["avg_turnover"] * 100, row["performance"]["test"]["ann_vol"] * 100
        mk = MARKERS[i % len(MARKERS)]
        ax.scatter(x, y, color=SERIES[i % len(SERIES)], marker=mk, s=90 if mk == "*" else 45,
                   edgecolor="white", lw=0.8, zorder=3, label=name_)
        ax.annotate(label(e), (x, y), xytext=(5, 3), textcoords="offset points", fontsize=7,
                    color=INK_2)
    ax.set_xlabel("Average one-way turnover per rebalance (%)")
    ax.set_ylabel("Realised GMV vol, test 2024-25 (%)")
    ax.legend(frameon=False, fontsize=7, loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(FIG_DIR / f"cov_study_turnover_vs_vol.{ext}")
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--phase", choices=("validate", "test", "figures"), required=True)
    args = ap.parse_args()
    if args.phase == "validate":
        run_validation()
    elif args.phase == "test":
        run_test()
    else:
        make_figures(json.loads(RESULT_FILE.read_text()))
