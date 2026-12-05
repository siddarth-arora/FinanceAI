"""Portfolio experiments reported in the paper (Sections 6.1, 6.2 and 6.5).

Run from the repository root with the virtual environment active:

    python paper/experiments/portfolio_experiments.py

Outputs JSON/CSV in paper/results/ and figures in paper/figures/.
Everything runs offline on the frozen Parquet dataset.
"""

from __future__ import annotations

import json
import time
from decimal import Decimal

import numpy as np
import pandas as pd

from common import (FIG_DIR, RES_DIR, SERIES, INK_2, MUTED, effective_n, ewma_cov,
                    jk_memmel, ledoit_wolf_cov, perf_stats, sample_cov, set_style)

from src.config import FRONTIER_POINTS, RISK_FREE_RATE, TRADING_DAYS
from src.data_loader import load_stock_prices
from src.optimizer import (generate_efficient_frontier, optimize_global_minimum_variance,
                           optimize_maximum_sharpe_ratio)
from src.pipeline import run_mpt_analysis
from src.portfolio import (calculate_portfolio_return, calculate_portfolio_variance,
                           calculate_sharpe_ratio, validate_weights)
from src.returns import calculate_daily_returns
from agent.allocation import allocate_amount
from agent.profiles import select_profiles

RF = RISK_FREE_RATE
TD = TRADING_DAYS
ESTIMATION_WINDOWS = (504, 252)      # ~2 years (primary) and ~1 year (robustness)
REBALANCE_EVERY = 21                 # ~monthly
FIRST_TRADE = 504                    # same out-of-sample start for every configuration
COST_BPS = (0, 10, 25, 50)
BOOTSTRAP_DRAWS = 300
BLOCK_MEAN = 21


def build_payload(mu: np.ndarray, cov: np.ndarray, tickers: list[str], start, end) -> dict:
    """Assemble a pipeline-shaped payload for one estimation window.

    Uses the baseline optimizers unchanged, so the profile selector receives
    exactly the structure that run_mpt_analysis().to_dict() would produce.
    """
    gmv = optimize_global_minimum_variance(cov).x
    ms = optimize_maximum_sharpe_ratio(mu, cov, RF).x
    frontier = generate_efficient_frontier(mu, cov, FRONTIER_POINTS, gmv_weights=gmv)
    ms_vol = float(np.sqrt(ms @ cov @ ms))
    return {
        "metadata": {
            "dataset_path": "window", "assets": tickers, "start_date": str(start),
            "end_date": str(end), "trading_days": TD, "risk_free_rate": RF,
            "constraints": {"fully_invested": True, "long_only": True, "leverage_allowed": False},
        },
        "annual_expected_returns": dict(zip(tickers, map(float, mu))),
        "annual_covariance": {a: {b: float(cov[i, j]) for j, b in enumerate(tickers)}
                              for i, a in enumerate(tickers)},
        "portfolios": {"maximum_sharpe": {"volatility": ms_vol}},
        "efficient_frontier": [
            {"target_return": p.target_return, "expected_return": p.expected_return,
             "variance": p.variance, "volatility": p.volatility,
             "weights": dict(zip(tickers, map(float, p.weights)))} for p in frontier
        ],
        "_gmv": gmv, "_ms": ms,
    }


def estimate(window: np.ndarray, estimator: str) -> tuple[np.ndarray, np.ndarray, float | None]:
    mu = window.mean(axis=0) * TD
    shrink = None
    if estimator == "sample":
        cov = sample_cov(window)
    elif estimator == "ledoit_wolf":
        cov, shrink = ledoit_wolf_cov(window)
    elif estimator == "ewma":
        cov = ewma_cov(window)
    else:
        raise ValueError(estimator)
    return mu, cov * TD, shrink


def walk_forward(returns: pd.DataFrame, window: int, estimators=("sample", "ledoit_wolf", "ewma")):
    r = returns.to_numpy()
    tickers = list(returns.columns)
    n_assets = r.shape[1]
    rebalance_days = list(range(FIRST_TRADE, len(r), REBALANCE_EVERY))
    targets: dict[str, list[np.ndarray]] = {}
    shrinkages = []
    solve_times = []
    frontier_failures: list[str] = []
    for t in rebalance_days:
        win = r[t - window:t]
        targets.setdefault("EW", []).append(np.full(n_assets, 1 / n_assets))
        for est in estimators:
            mu, cov, shrink = estimate(win, est)
            if shrink is not None:
                shrinkages.append(shrink)
            tic = time.perf_counter()
            if est == "sample":
                targets.setdefault("GMV|sample", []).append(optimize_global_minimum_variance(cov).x)
                targets.setdefault("MaxSharpe|sample", []).append(
                    optimize_maximum_sharpe_ratio(mu, cov, RF).x)
                try:
                    payload = build_payload(mu, cov, tickers, returns.index[t - window].date(),
                                            returns.index[t - 1].date())
                    profiles = select_profiles(payload)
                    for name in ("medium", "high"):
                        w = np.array([profiles[name].weights[k] for k in tickers])
                        targets.setdefault(f"{name.title()}|sample", []).append(w)
                except RuntimeError:
                    # The baseline refuses an unverified frontier point. The profile
                    # strategies then keep their previous targets for this month.
                    frontier_failures.append(str(returns.index[t].date()))
                    for name in ("Medium", "High"):
                        previous = targets.get(f"{name}|sample")
                        targets.setdefault(f"{name}|sample", []).append(
                            previous[-1] if previous else targets["MaxSharpe|sample"][-1])
            else:
                targets.setdefault(f"GMV|{est}", []).append(optimize_global_minimum_variance(cov).x)
                targets.setdefault(f"MaxSharpe|{est}", []).append(
                    optimize_maximum_sharpe_ratio(mu, cov, RF).x)
            solve_times.append(time.perf_counter() - tic)

    results = {}
    for name, wlist in targets.items():
        gross, turnovers = simulate(r, rebalance_days, wlist)
        results[name] = {"gross": gross, "turnover": turnovers, "weights": np.array(wlist)}
    index = returns.index[FIRST_TRADE:]
    return results, index, rebalance_days, shrinkages, solve_times, frontier_failures


def simulate(r: np.ndarray, rebalance_days: list[int], wlist: list[np.ndarray]):
    """Buy at each rebalance, let weights drift with prices until the next one.

    Turnover is one-way: sum |w_target - w_drifted|. The initial purchase from
    cash is not counted, identically for every strategy.
    """
    daily = []
    turnovers = []
    current = None
    bounds = rebalance_days + [len(r)]
    for k, start in enumerate(rebalance_days):
        target = validate_weights(wlist[k], r.shape[1])
        target = np.clip(target, 0, None) / np.clip(target, 0, None).sum()
        turnovers.append(0.0 if current is None else float(np.abs(target - current).sum()))
        w = target.copy()
        for t in range(start, bounds[k + 1]):
            rp = float(w @ r[t])
            daily.append(rp)
            w = w * (1 + r[t]) / (1 + rp)
        current = w
    return np.array(daily), np.array(turnovers)


def apply_costs(gross: np.ndarray, turnovers: np.ndarray, bps: float) -> np.ndarray:
    net = gross.copy()
    for k, to in enumerate(turnovers):
        net[k * REBALANCE_EVERY] -= to * bps / 1e4
    return net


def bootstrap_weights(returns: pd.DataFrame, draws: int, seed: int = 7):
    """Stationary bootstrap (Politis-Romano) of daily returns, re-optimised each draw."""
    rng = np.random.default_rng(seed)
    r = returns.to_numpy()
    n = len(r)
    p = 1 / BLOCK_MEAN
    out = {"GMV": [], "MaxSharpe": []}
    for _ in range(draws):
        idx = np.empty(n, dtype=int)
        idx[0] = rng.integers(n)
        for t in range(1, n):
            idx[t] = rng.integers(n) if rng.random() < p else (idx[t - 1] + 1) % n
        sample = r[idx]
        mu = sample.mean(axis=0) * TD
        cov = sample_cov(sample) * TD
        out["GMV"].append(optimize_global_minimum_variance(cov).x)
        out["MaxSharpe"].append(optimize_maximum_sharpe_ratio(mu, cov, RF).x)
    return {k: np.array(v) for k, v in out.items()}


def main() -> None:
    set_style()
    import matplotlib.pyplot as plt

    prices = load_stock_prices()
    returns = calculate_daily_returns(prices)
    tickers = list(returns.columns)
    out: dict = {"config": {
        "estimation_windows": ESTIMATION_WINDOWS, "rebalance_every_days": REBALANCE_EVERY,
        "first_trade_index": FIRST_TRADE, "first_trade_date": str(returns.index[FIRST_TRADE].date()),
        "last_date": str(returns.index[-1].date()), "cost_bps": COST_BPS, "risk_free_rate": RF,
        "bootstrap_draws": BOOTSTRAP_DRAWS, "bootstrap_mean_block": BLOCK_MEAN,
        "observations_prices": len(prices), "observations_returns": len(returns),
    }}

    # ------------------------------------------------------------------ 1. dataset
    first_valid = {t: str(prices[t].first_valid_index().date()) for t in tickers}
    asset_stats = {t: {"ann_return": float(returns[t].mean() * TD),
                       "ann_vol": float(returns[t].std(ddof=1) * np.sqrt(TD)),
                       "first": first_valid[t]} for t in tickers}
    corr = returns.corr().to_numpy()
    off = corr[~np.eye(len(tickers), dtype=bool)]
    out["dataset"] = {"assets": asset_stats, "start": str(prices.index[0].date()),
                      "end": str(prices.index[-1].date()),
                      "mean_pairwise_corr": float(off.mean()), "min_corr": float(off.min()),
                      "max_corr": float(off.max()),
                      "cond_number_sample_cov": float(np.linalg.cond(sample_cov(returns.to_numpy())))}

    # ------------------------------------------------------------------ 2. in-sample
    timings = {}
    tic = time.perf_counter()
    result = run_mpt_analysis()
    timings["pipeline_first_run_s"] = time.perf_counter() - tic
    payload = result.to_dict()
    mu = result.annual_expected_returns.to_numpy()
    cov = result.annual_covariance.to_numpy()
    profiles = select_profiles(payload)
    ew = np.full(len(tickers), 1 / len(tickers))
    in_sample = {}
    gmv_w = np.array([payload["portfolios"]["global_minimum_variance"]["weights"][t] for t in tickers])
    ms_w = np.array([payload["portfolios"]["maximum_sharpe"]["weights"][t] for t in tickers])
    candidates = {"Equal weight": ew, "GMV": gmv_w, "Maximum Sharpe": ms_w}
    for name in ("low", "medium", "high"):
        candidates[f"Profile: {name}"] = np.array([profiles[name].weights[t] for t in tickers])
    for name, w in candidates.items():
        ret = calculate_portfolio_return(w, mu)
        vol = float(np.sqrt(calculate_portfolio_variance(w, cov)))
        in_sample[name] = {
            "expected_return": ret, "volatility": vol,
            "sharpe": calculate_sharpe_ratio(w, mu, cov, RF),
            "max_weight": float(w.max()), "max_weight_asset": tickers[int(w.argmax())],
            "effective_n": effective_n(w), "holdings_over_1pct": int((w > 0.01).sum()),
            "weights": dict(zip(tickers, map(float, w))),
        }
    for name in ("low", "medium", "high"):
        in_sample[f"Profile: {name}"]["frontier_index"] = profiles[name].selection["frontier_index"]
        in_sample[f"Profile: {name}"]["warnings"] = profiles[name].warnings
    # Risk contributions for GMV and Max Sharpe.
    for name, w in (("GMV", gmv_w), ("Maximum Sharpe", ms_w)):
        marginal = cov @ w
        rc = w * marginal / (w @ cov @ w)
        in_sample[name]["risk_contribution"] = dict(zip(tickers, map(float, rc)))
    out["in_sample"] = in_sample
    out["frontier"] = [{"ret": p["expected_return"], "vol": p["volatility"]}
                       for p in payload["efficient_frontier"]]
    out["frontier_sharpe_range"] = [
        float(min((p["expected_return"] - RF) / p["volatility"] for p in payload["efficient_frontier"])),
        float(max((p["expected_return"] - RF) / p["volatility"] for p in payload["efficient_frontier"]))]
    ms_on_frontier_gap = min(abs(p["volatility"] - in_sample["Maximum Sharpe"]["volatility"])
                             for p in payload["efficient_frontier"])
    out["medium_vs_ms_vol_gap"] = ms_on_frontier_gap

    # ------------------------------------------------------------------ 3. walk-forward
    wf = {}
    curves = {}
    for window in ESTIMATION_WINDOWS:
        tic = time.perf_counter()
        res, index, rebal, shrinks, solve_times, failures = walk_forward(returns, window)
        elapsed = time.perf_counter() - tic
        table = {}
        ew_gross = res["EW"]["gross"]
        for name, r_ in res.items():
            row = perf_stats(r_["gross"], RF)
            row["avg_turnover"] = float(r_["turnover"][1:].mean())
            row["annual_turnover"] = float(r_["turnover"][1:].sum() / (len(r_["gross"]) / TD))
            for bps in COST_BPS[1:]:
                net = apply_costs(r_["gross"], r_["turnover"], bps)
                s = perf_stats(net, RF)
                row[f"sharpe_net_{bps}bps"] = s["sharpe"]
                row[f"ann_return_net_{bps}bps"] = s["ann_return"]
            # Weight stability: mean L1 change between consecutive targets.
            W = r_["weights"]
            row["target_weight_change_l1"] = float(np.abs(np.diff(W, axis=0)).sum(axis=1).mean())
            row["avg_effective_n"] = float(np.mean([effective_n(w) for w in W]))
            row["avg_max_weight"] = float(W.max(axis=1).mean())
            if name != "EW":
                z, pval = jk_memmel(r_["gross"], ew_gross, RF / TD)
                row["jk_z_vs_ew"], row["jk_p_vs_ew"] = z, pval
            table[name] = row
            if window == ESTIMATION_WINDOWS[0]:
                curves[name] = np.cumprod(1 + r_["gross"])
        wf[str(window)] = {"table": table, "rebalances": len(rebal),
                           "oos_start": str(index[0].date()), "oos_end": str(index[-1].date()),
                           "oos_days": len(index), "elapsed_s": elapsed,
                           "frontier_failures": failures,
                           "mean_solve_s_per_rebalance_estimator": float(np.mean(solve_times)),
                           "lw_shrinkage_mean": float(np.mean(shrinks)) if shrinks else None,
                           "lw_shrinkage_range": [float(np.min(shrinks)), float(np.max(shrinks))] if shrinks else None}
        if window == ESTIMATION_WINDOWS[0]:
            curve_index = index
            ms_weights_path = res["MaxSharpe|sample"]["weights"]
            gmv_weights_path = res["GMV|sample"]["weights"]
            rebal_dates = [returns.index[t] for t in rebal]
    out["walk_forward"] = wf

    # ------------------------------------------------------------------ 4. bootstrap
    tic = time.perf_counter()
    boot = bootstrap_weights(returns, BOOTSTRAP_DRAWS)
    out["bootstrap"] = {
        name: {"mean": dict(zip(tickers, map(float, W.mean(axis=0)))),
               "std": dict(zip(tickers, map(float, W.std(axis=0, ddof=1)))),
               "p05": dict(zip(tickers, map(float, np.percentile(W, 5, axis=0)))),
               "p95": dict(zip(tickers, map(float, np.percentile(W, 95, axis=0)))),
               "share_zero": dict(zip(tickers, map(float, (W < 1e-4).mean(axis=0)))),
               "mean_l1_from_full_sample": float(np.abs(W - (gmv_w if name == "GMV" else ms_w)).sum(axis=1).mean()),
               } for name, W in boot.items()}
    out["bootstrap"]["elapsed_s"] = time.perf_counter() - tic

    # ------------------------------------------------------------------ 5. validation
    val = {}
    frontier = payload["efficient_frontier"]
    worst_sum = max(abs(sum(p["weights"].values()) - 1) for p in frontier)
    worst_neg = min(min(p["weights"].values()) for p in frontier)
    worst_hi = max(max(p["weights"].values()) for p in frontier)
    recompute_err = 0.0
    target_err = 0.0
    for p in frontier:
        w = np.array([p["weights"][t] for t in tickers])
        recompute_err = max(recompute_err, abs(calculate_portfolio_return(w, mu) - p["expected_return"]),
                            abs(np.sqrt(calculate_portfolio_variance(w, cov)) - p["volatility"]))
        target_err = max(target_err, abs(p["expected_return"] - p["target_return"]))
    vols = [p["volatility"] for p in frontier]
    val["frontier_points"] = len(frontier)
    val["max_abs_weight_sum_error"] = worst_sum
    val["min_weight"] = worst_neg
    val["max_weight"] = worst_hi
    val["max_metric_recompute_error"] = recompute_err
    val["max_target_return_error"] = target_err
    val["volatility_monotone"] = bool(np.all(np.diff(vols) >= -1e-8))
    # Optimality cross-checks: no frontier point beats GMV variance or MS Sharpe.
    val["gmv_vs_frontier0_l1"] = float(np.abs(gmv_w - np.array([frontier[0]["weights"][t] for t in tickers])).sum())
    val["ms_sharpe_minus_best_frontier"] = in_sample["Maximum Sharpe"]["sharpe"] - out["frontier_sharpe_range"][1]
    # Reproducibility: repeat the pipeline and compare every number in the payload.
    reps = []
    base = json.dumps({k: v for k, v in payload.items()}, sort_keys=True)
    times = []
    for _ in range(10):
        tic = time.perf_counter()
        again = run_mpt_analysis().to_dict()
        times.append(time.perf_counter() - tic)
        reps.append(json.dumps(again, sort_keys=True) == base)
    val["reproducible_runs_identical"] = f"{sum(reps)}/{len(reps)}"
    timings["pipeline_mean_s"] = float(np.mean(times))
    timings["pipeline_std_s"] = float(np.std(times, ddof=1))
    # Component timings.
    for label, fn in (("gmv", lambda: optimize_global_minimum_variance(cov)),
                      ("max_sharpe", lambda: optimize_maximum_sharpe_ratio(mu, cov, RF)),
                      ("frontier_50", lambda: generate_efficient_frontier(mu, cov, FRONTIER_POINTS, gmv_weights=gmv_w)),
                      ("profiles", lambda: select_profiles(payload))):
        ts = []
        for _ in range(20):
            tic = time.perf_counter(); fn(); ts.append(time.perf_counter() - tic)
        timings[f"{label}_mean_ms"] = float(np.mean(ts) * 1e3)
    # Allocation consistency across amounts, currencies and profiles.
    amounts = ["1000.00", "10000.00", "25000.00", "100000.00", "250000.00", "1234567.89",
               "99.99", "500000.00", "7.77", "50000.00"]
    alloc_cases = 0
    exact_target = 0
    display_reconciles = 0
    max_display_dev = Decimal(0)
    max_weight_dev = 0.0
    alloc_times = []
    for profile in ("low", "medium", "high"):
        for currency in ("USD", "INR"):
            for amount in amounts:
                tic = time.perf_counter()
                a = allocate_amount(amount, currency, payload, profile)
                d = a.to_dict()
                alloc_times.append(time.perf_counter() - tic)
                alloc_cases += 1
                w = a.target_profile.weights
                ok = all(a.target_amounts[t] == Decimal(amount) * Decimal(str(w[t])) for t in tickers)
                exact_target += ok
                disp = d["display"]
                total = sum(Decimal(v) for v in disp["amounts"].values()) + Decimal(disp["hidden_amount"])
                display_reconciles += (total == Decimal(amount) and disp["total"] == amount)
                for t in tickers:
                    dev = abs(Decimal(disp["amounts"][t]) - a.target_amounts[t])
                    max_display_dev = max(max_display_dev, dev)
                    implied = float(Decimal(disp["amounts"][t]) / Decimal(amount))
                    if Decimal(amount) >= 1000:
                        max_weight_dev = max(max_weight_dev, abs(implied - w[t]))
                # Weights carried into the allocation are the frontier weights, bit for bit.
                idx = a.target_profile.selection["frontier_index"]
                assert w == frontier[idx]["weights"]
    val["allocation_cases"] = alloc_cases
    val["allocation_exact_targets"] = exact_target
    val["allocation_display_reconciles"] = display_reconciles
    val["allocation_max_display_minus_target"] = str(max_display_dev)
    val["allocation_max_display_weight_dev_amount_ge_1000"] = max_weight_dev
    timings["allocation_mean_ms"] = float(np.mean(alloc_times) * 1e3)
    out["validation"] = val
    out["timings"] = timings

    (RES_DIR / "portfolio_results.json").write_text(json.dumps(out, indent=2, default=str))

    # ------------------------------------------------------------------ figures
    # Figure 3: efficient frontier
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    fv = np.array([p["volatility"] for p in frontier])
    fr = np.array([p["expected_return"] for p in frontier])
    ax.plot(fv * 100, fr * 100, color=SERIES[0], lw=2, label="Efficient frontier (50 sampled points)", zorder=2)
    ax.scatter(fv * 100, fr * 100, s=7, color=SERIES[0], zorder=3)
    av = np.sqrt(np.diag(cov))
    ax.scatter(av * 100, mu * 100, s=26, color="white", edgecolor=INK_2, lw=1, zorder=3,
               label="Individual stocks")
    offsets = {"NVDA": (-6, 6), "PG": (6, -2), "JNJ": (6, -4), "XOM": (6, 0), "GOOGL": (5, 2),
               "META": (6, 0), "JPM": (6, -6), "AMZN": (6, -4), "MSFT": (6, -8), "AAPL": (-30, -5)}
    for t, x, y in zip(tickers, av, mu):
        ax.annotate(t, (x * 100, y * 100), xytext=offsets.get(t, (5, 2)), textcoords="offset points",
                    fontsize=7, color=INK_2)
    ms = in_sample["Maximum Sharpe"]
    gm = in_sample["GMV"]
    eqw = in_sample["Equal weight"]
    xs = np.linspace(0, fv.max() * 100, 50)
    ax.plot(xs, RF * 100 + ms["sharpe"] * xs, color=MUTED, lw=1, ls="--", zorder=1,
            label="Capital allocation line ($r_f$ = 4%)")
    ax.scatter(gm["volatility"] * 100, gm["expected_return"] * 100, marker="s", s=60, color=SERIES[2],
               edgecolor="white", lw=1.2, zorder=5, label=f"GMV (Sharpe {gm['sharpe']:.2f})")
    ax.scatter(ms["volatility"] * 100, ms["expected_return"] * 100, marker="*", s=150, color=SERIES[1],
               edgecolor="white", lw=1, zorder=5, label=f"Maximum Sharpe (Sharpe {ms['sharpe']:.2f})")
    ax.scatter(eqw["volatility"] * 100, eqw["expected_return"] * 100, marker="D", s=40, color=SERIES[3],
               edgecolor="white", lw=1, zorder=5, label=f"Equal weight (Sharpe {eqw['sharpe']:.2f})")
    for name, mk in (("low", "o"), ("medium", "o"), ("high", "o")):
        p = in_sample[f"Profile: {name}"]
        ax.scatter(p["volatility"] * 100, p["expected_return"] * 100, marker=mk, s=70, facecolor="none",
                   edgecolor=SERIES[6], lw=1.4, zorder=6, label="Low / medium / high profiles" if name == "low" else None)
        ax.annotate(name, (p["volatility"] * 100, p["expected_return"] * 100), xytext=(-4, 8),
                    textcoords="offset points", fontsize=7, color=SERIES[6], ha="right")
    ax.set_xlabel("Annualised volatility (%)")
    ax.set_ylabel("Annualised historical expected return (%)")
    ax.set_xlim(0, max(av.max(), fv.max()) * 100 + 4)
    ax.set_ylim(0, mu.max() * 100 + 6)
    ax.legend(loc="upper left", frameon=True, framealpha=0.95, edgecolor="none")
    fig.savefig(FIG_DIR / "fig3_efficient_frontier.pdf")
    fig.savefig(FIG_DIR / "fig3_efficient_frontier.png")
    plt.close(fig)

    # Figure 6: (a) out-of-sample wealth, (b) bootstrap weight dispersion
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    show = [("EW", "Equal weight", SERIES[3], "-"), ("GMV|sample", "GMV", SERIES[2], "-"),
            ("MaxSharpe|sample", "Maximum Sharpe", SERIES[1], "-"),
            ("High|sample", "High profile", SERIES[6], "--"),
            ("GMV|ledoit_wolf", "GMV (Ledoit-Wolf)", SERIES[0], ":")]
    for key, label, color, ls in show:
        ax.plot(curve_index, curves[key], color=color, ls=ls, lw=1.4, label=label)
    ax.axhline(1, color=MUTED, lw=0.8)
    ax.set_ylabel("Growth of 1 unit (gross of costs)")
    ax.set_title("(a) Walk-forward, 504-day window, monthly rebalance", loc="left")
    ax.legend(frameon=False, loc="upper left")
    for lab in ax.get_xticklabels():
        lab.set_rotation(0)
    import matplotlib.dates as mdates
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    ax = axes[1]
    pos = np.arange(len(tickers))
    for j, (name, color, shift) in enumerate((("GMV", SERIES[2], -0.2), ("MaxSharpe", SERIES[1], 0.2))):
        W = boot[name] * 100
        bp = ax.boxplot([W[:, i] for i in range(len(tickers))], positions=pos + shift, widths=0.34,
                        patch_artist=True, showfliers=False, medianprops={"color": "white", "lw": 1.2},
                        whiskerprops={"color": color}, capprops={"color": color})
        for box in bp["boxes"]:
            box.set_facecolor(color); box.set_edgecolor(color)
    ax.set_xticks(pos, tickers, rotation=60)
    ax.set_ylabel("Weight across bootstrap samples (%)")
    ax.set_title(f"(b) Weight dispersion, {BOOTSTRAP_DRAWS} stationary-bootstrap draws", loc="left")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=SERIES[2], label="GMV"), Patch(color=SERIES[1], label="Maximum Sharpe")],
              frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig6_walkforward_stability.pdf")
    fig.savefig(FIG_DIR / "fig6_walkforward_stability.png")
    plt.close(fig)

    # Per-rebalance target weights (kept as data for the text).
    pd.DataFrame(ms_weights_path, index=rebal_dates, columns=tickers).to_csv(RES_DIR / "wf_maxsharpe_weights.csv")
    pd.DataFrame(gmv_weights_path, index=rebal_dates, columns=tickers).to_csv(RES_DIR / "wf_gmv_weights.csv")
    print(json.dumps({k: out[k] for k in ("validation", "timings")}, indent=2, default=str))


if __name__ == "__main__":
    main()
