"""Walk-forward A/B test: historical-mean mu versus forecast mu.

Run from the repository root with the virtual environment active:

    python -m forecast.experiment

Everything runs offline on the frozen Parquet dataset. The covariance is the
harness's 504-day sample covariance for every mu source, so only mu differs.
Outputs go to forecast/results/ (JSON, CSV and RESULTS.md); paper/results/ is
not touched.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "paper" / "experiments"))

from common import jk_memmel, perf_stats, sample_cov  # noqa: E402
from portfolio_experiments import (FIRST_TRADE, REBALANCE_EVERY, apply_costs,  # noqa: E402
                                   build_payload, simulate)

from agent.profiles import select_profiles  # noqa: E402
from forecast.blend import MIN_FRONTIER_SPAN, frontier_span  # noqa: E402
from forecast.dataset import HORIZON, HIST_WINDOW, LABEL, annualise, build_frame  # noqa: E402
from forecast.evaluate import ic_permutation_p, per_stock, prediction_metrics  # noqa: E402
from forecast.models import forecast_at  # noqa: E402
from src.config import RISK_FREE_RATE, TRADING_DAYS  # noqa: E402
from src.data_loader import load_stock_prices  # noqa: E402
from src.optimizer import optimize_global_minimum_variance, optimize_maximum_sharpe_ratio  # noqa: E402
from src.returns import calculate_daily_returns  # noqa: E402

RF = RISK_FREE_RATE
TD = TRADING_DAYS
OUT_DIR = REPO_ROOT / "forecast" / "results"

METHODS = ("hist_mean", "zero", "constant", "momentum_12m", "reversal_1m",
           "ridge", "gbt", "blend_ridge", "blend_gbt", "bayes_stein", "xs_ridge", "combo")
# Round 2: specified after diagnosing round 1 as overfitting, then run once.
ROUND2 = ("bayes_stein", "xs_ridge", "combo")
# Zero and constant are flat across stocks, which collapses the frontier; they
# are prediction baselines only. Reversal is reported as a prediction baseline.
MU_SOURCES = ("hist_mean", "momentum_12m", "ridge", "gbt", "blend_ridge", "blend_gbt") + ROUND2
SHOWCASE = ("NVDA", "AAPL", "JPM", "XOM")
LABELS = {
    "hist_mean": "Historical mean (current)", "zero": "Zero", "constant": "Constant (pooled mean)",
    "momentum_12m": "Momentum 12m", "reversal_1m": "Reversal 1m", "ridge": "Ridge",
    "gbt": "Gradient-boosted trees", "blend_ridge": "Blend: Ridge + hist", "blend_gbt": "Blend: GBT + hist",
    "bayes_stein": "Bayes-Stein (R2)", "xs_ridge": "Cross-sectional Ridge (R2)",
    "combo": "Combo: BS + XS Ridge (R2)",
}


def run_forecasts(prices: pd.DataFrame, origins: list[int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = build_frame(prices)
    r = calculate_daily_returns(prices).to_numpy()
    tickers = list(prices.columns)
    records, infos = [], []
    for origin in origins:
        # Returns index `origin` == price position `origin`; same window as the harness.
        preds, info = forecast_at(frame, origin, window=r[origin - HIST_WINDOW:origin])
        rows = frame[frame["pos"] == origin]
        date = prices.index[origin]
        block = pd.DataFrame(preds, index=rows.index.get_level_values("ticker"))
        block["actual"] = rows[LABEL].to_numpy()
        block = block.reindex(tickers)
        block.index = pd.MultiIndex.from_product([[date], tickers], names=["date", "ticker"])
        records.append(block)
        infos.append({"date": str(date.date()), **info})
    return pd.concat(records), pd.DataFrame(infos)


def run_portfolios(returns: pd.DataFrame, preds: pd.DataFrame, origins: list[int]) -> dict:
    r = returns.to_numpy()
    tickers = list(returns.columns)
    n = len(tickers)
    targets: dict[str, list[np.ndarray]] = {"EW": [], "GMV": []}
    events = {src: {"max_sharpe_failed": 0, "flat_mu_guard": 0, "frontier_failed": 0}
              for src in MU_SOURCES}
    mu_levels = {src: [] for src in MU_SOURCES}
    for t in origins:
        win = r[t - HIST_WINDOW:t]
        cov = sample_cov(win) * TD
        gmv = optimize_global_minimum_variance(cov).x
        targets["EW"].append(np.full(n, 1 / n))
        targets["GMV"].append(gmv)
        date = returns.index[t - 1]   # last return in the window = price position t
        for src in MU_SOURCES:
            mu = annualise(preds.loc[date, src].reindex(tickers).to_numpy())
            if src == "hist_mean":
                # Same mu the harness uses: window mean daily return x 252.
                assert np.allclose(mu, win.mean(axis=0) * TD, rtol=1e-10, atol=1e-12)
            mu_levels[src].append(mu)
            ms_key, med_key, high_key = (f"MaxSharpe|{src}", f"Medium|{src}", f"High|{src}")
            try:
                ms = optimize_maximum_sharpe_ratio(mu, cov, RF).x
            except RuntimeError:
                events[src]["max_sharpe_failed"] += 1
                ms = targets[ms_key][-1] if targets.get(ms_key) else gmv
            targets.setdefault(ms_key, []).append(ms)
            profile_weights = None
            if frontier_span(mu, gmv) < MIN_FRONTIER_SPAN:
                events[src]["flat_mu_guard"] += 1
            else:
                try:
                    payload = build_payload(mu, cov, tickers, returns.index[t - HIST_WINDOW].date(), date.date())
                    profiles = select_profiles(payload)
                    profile_weights = {k: np.array([profiles[k].weights[x] for x in tickers])
                                       for k in ("medium", "high")}
                except RuntimeError:
                    events[src]["frontier_failed"] += 1
            for key, name in ((med_key, "medium"), (high_key, "high")):
                if profile_weights is not None:
                    w = profile_weights[name]
                else:
                    # Same rule as the harness: keep last month's target, else Max Sharpe.
                    w = targets[key][-1] if targets.get(key) else ms
                targets.setdefault(key, []).append(w)

    table = {}
    ew_gross = None
    gross_by = {}
    for name, wlist in targets.items():
        gross, turnover = simulate(r, origins, wlist)
        gross_by[name] = gross
        row = perf_stats(gross, RF)
        row["annual_turnover"] = float(turnover[1:].sum() / (len(gross) / TD))
        row["sharpe_net_25bps"] = perf_stats(apply_costs(gross, turnover, 25), RF)["sharpe"]
        row["avg_max_weight"] = float(np.array(wlist).max(axis=1).mean())
        table[name] = row
        if name == "EW":
            ew_gross = gross
    for name, row in table.items():
        if name != "EW":
            row["jk_p_vs_ew"] = jk_memmel(gross_by[name], ew_gross, RF / TD)[1]
        kind, _, src = name.partition("|")
        if src and src != "hist_mean":
            row["jk_p_vs_hist"] = jk_memmel(gross_by[name], gross_by[f"{kind}|hist_mean"], RF / TD)[1]
    mean_mu = {src: float(np.mean(v)) for src, v in mu_levels.items()}
    # How far apart the stocks' mu are on an average month: what the optimizer can act on.
    spread = {src: float(np.mean([np.std(m, ddof=1) for m in v])) for src, v in mu_levels.items()}
    return {"table": table, "events": events, "mean_annual_mu": mean_mu, "mu_spread": spread,
            "oos_start": str(returns.index[origins[0]].date()), "oos_end": str(returns.index[-1].date()),
            "rebalances": len(origins)}


# ---------------------------------------------------------------------- report

def pct(x: float, digits: int = 1) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:.{digits}f}%"


def num(x: float, digits: int = 3) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{digits}f}"


def md_table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(header))) + "|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def write_report(prices, preds, infos, metrics, ic_p, stock_tables, portfolio) -> str:
    scored = preds.dropna(subset=["actual"])
    n_dates = scored.index.get_level_values("date").nunique()
    first, last = scored.index.get_level_values("date")[[0, -1]]
    out = [
        "# Forecast experiment results",
        "",
        "Generated by `python -m forecast.experiment`. Every number below is **repository evidence**: "
        "measured by this script on the frozen dataset "
        f"({prices.index[0].date()} to {prices.index[-1].date()}, {prices.shape[1]} stocks). "
        "Nothing here is a manuscript claim, and none of it is a promise about future returns.",
        "",
        "## Setup",
        "",
        f"- **Target:** each stock's simple return over the next {HORIZON} trading days, `P[t+21] / P[t] - 1`, "
        "the exact holding period of the walk-forward harness.",
        "- **Features** (prices up to `t` only): past 1/3/6/12-month returns, distance from the 50- and 200-day "
        "moving averages, 3-month volatility, drawdown from the 12-month high.",
        "- **Training:** one pooled model for all ten stocks, refitted at every monthly origin on rows whose label "
        "had fully matured (purged at the boundary). Ridge's penalty and each blend weight `a` are chosen on the "
        "last 126 matured origins, with that block purged from the inner training set. Tree settings are fixed.",
        f"- **Test origins:** {n_dates} monthly origins with a known 21-day outcome, {first.date()} to {last.date()}. "
        f"The {len(infos)}th origin is used in the portfolio test but has only a partial holding period, so it is "
        "excluded from prediction metrics.",
        "- **Current method** (`hist_mean`): trailing 504-day mean daily return x 21, identical to the harness's mu.",
        "- **Horizon conversion (assumption):** a 21-day forecast enters the optimizer as `12 x r21` "
        "(daily-equivalent `r21/21`, x252), the repository's arithmetic convention. It is not CAGR, and it scales "
        "forecast noise by 12 too.",
        "- **Portfolio test:** same walk-forward as the paper (monthly rebalance from 2023-01, 504-day sample "
        "covariance for every method, long-only, fully invested, rf = 4%). Only mu changes. GMV ignores mu, so it "
        "is shown once.",
        "",
        "- **Round 2** (methods marked R2): added after round 1 was diagnosed as overfitting (section 0), "
        "specified before being run, run once and all reported. Bayes-Stein (Jorion 1986) shrinks each historical "
        "mean towards the minimum-variance portfolio's mean with a closed-form intensity. Cross-sectional Ridge "
        "ranks every feature (and the historical mean) across stocks per date, predicts each stock's return "
        "relative to that month's average, and adds back the average historical mean. Combo is their simple average.",
        "",
        "## 0. Diagnosis: why round 1 lost to the historical mean",
        "",
    ]
    up_tr = [infos["ridge_train_r2"].mean(), infos["gbt_train_r2"].mean()]
    actual = scored["actual"]
    market = actual.groupby(level="date").transform("mean")
    market_share = float(((market - actual.mean()) ** 2).sum() / ((actual - actual.mean()) ** 2).sum())
    out += [md_table(["Model", "Train R2 (in-sample)", "Test R2 vs hist", "Mean forecast bias"], [
        [LABELS[m], num(tr), num(metrics[m]["r2_vs_hist_mean"]), pct(float((scored[m] - actual).mean()), 2)]
        for m, tr in zip(("ridge", "gbt"), up_tr)]), "",
        "- **Overfitting, not underfitting.** Both models fit their training rows (the trees much more) and do worse "
        "than the historical mean on new months. An underfit model would score about the same in and out of "
        "sample. Ridge picking its strongest penalty most months points the same way: the less it learned, the "
        "better it did.",
        "- **Why it overfits with ~10,000 rows:** 21-day labels taken every day overlap, so there are only about "
        "as many independent outcomes as months, and monthly stock returns are mostly noise "
        f"(RMSE of every method is about {pct(metrics['hist_mean']['rmse'], 0)} per month).",
        f"- **Market-wide moves:** {pct(market_share, 0)} of the outcome variance is the month's average move "
        "across all ten stocks, which these stock features cannot foresee.",
        "- **Regime shift:** training started in 2021-22 (a falling market), testing ran through a rally, so "
        "the models forecast too low on average (the bias column).",
        "",
        f"## 1. Prediction accuracy (all stocks, {n_dates} origins x {prices.shape[1]} stocks)",
        "",
        "Returns are 21-day returns. R2 > 0 means lower squared error than the reference. Rank IC is the "
        "per-date Spearman correlation between forecasts and outcomes across the ten stocks; it is undefined for "
        "flat forecasts. The p-value shuffles forecasts within each date 2,000 times (one-sided).",
        "",
    ]
    rows = []
    for m in METHODS:
        x = metrics[m]
        rows.append([LABELS[m], pct(x["rmse"], 2), pct(x["mae"], 2), num(x["r2_vs_hist_mean"]), num(x["r2_vs_zero"]),
                     num(x["mean_rank_ic"]), num(x["ic_t_stat"], 2), num(ic_p[m], 3), pct(x["hit_rate"], 0)])
    up_share = float((scored["actual"] > 0).mean())
    out += [md_table(["Method", "RMSE", "MAE", "R2 vs hist", "R2 vs zero", "Mean rank IC", "IC t", "IC p",
                      "Sign hit rate"], rows), "",
            f"Base rate for the sign hit rate: {pct(up_share, 0)} of stock-months went up, so a forecast that "
            "is always positive scores that much without any skill. Zero makes no up/down call (n/a).", ""]

    out += [
        f"## 2. Expected vs actual 21-day return per stock (average over {n_dates} months)",
        "",
        "`Actual` is the realised 21-day return averaged over the test months. The other columns are the average "
        "21-day forecast each method made for that stock. Multiply by 12 for the annual figure the optimizer sees.",
        "",
    ]
    tickers = list(prices.columns)
    shown = ("hist_mean", "ridge", "gbt", "blend_ridge") + ROUND2
    rows = [[t, pct(stock_tables["hist_mean"].loc[t, "mean_actual"], 2)]
            + [pct(stock_tables[m].loc[t, "mean_pred"], 2) for m in shown] for t in tickers]
    out += [md_table(["Stock", "Actual"] + [LABELS[m] for m in shown], rows), ""]
    out += ["Mean absolute error per stock (lower is better):", ""]
    rows = [[t] + [pct(stock_tables[m].loc[t, "mae"], 2) for m in shown] for t in tickers]
    out += [md_table(["Stock"] + [LABELS[m] for m in shown], rows), ""]
    out += ["Share of months where the forecast had the right sign (up/down):", ""]
    rows = [[t] + [pct(stock_tables[m].loc[t, "hit_rate"], 0) for m in shown] for t in tickers]
    out += [md_table(["Stock"] + [LABELS[m] for m in shown], rows), ""]

    out += ["## 3. Month by month for selected stocks", "",
            "Forecast made at the close of `Date` for the following 21 trading days, against what happened. "
            "Full data for every stock is in `predictions.csv`.", ""]
    month_cols = ("hist_mean", "ridge", "blend_ridge") + ROUND2
    for t in SHOWCASE:
        s = scored.xs(t, level="ticker")
        out += [f"### {t}", ""]
        rows = [[str(d.date()), pct(r_["actual"])] + [pct(r_[m]) for m in month_cols] for d, r_ in s.iterrows()]
        rows.append(["**MAE**", ""] + [f"**{pct((s[m] - s['actual']).abs().mean())}**" for m in month_cols])
        out += [md_table(["Date", "Actual"] + [LABELS[m] for m in month_cols], rows), ""]

    tab = portfolio["table"]
    out += [
        "## 4. Portfolio comparison (walk-forward, gross of costs unless noted)",
        "",
        f"{portfolio['rebalances']} monthly rebalances, {portfolio['oos_start']} to {portfolio['oos_end']}. "
        "Turnover is one-way per year. JK p is the Jobson-Korkie-Memmel test that the two Sharpe ratios are equal.",
        "",
    ]
    order = ["EW", "GMV"] + [f"{k}|{s}" for k in ("MaxSharpe", "Medium", "High") for s in MU_SOURCES]
    rows = []
    for key in order:
        x = tab[key]
        kind, _, src = key.partition("|")
        name = {"EW": "Equal weight", "GMV": "GMV (mu not used)"}.get(key, f"{kind} / {LABELS.get(src, src)}")
        rows.append([name, pct(x["ann_return"]), pct(x["ann_vol"]), num(x["sharpe"], 3), pct(x["max_drawdown"]),
                     num(x["annual_turnover"], 2), num(x["sharpe_net_25bps"], 3), pct(x["avg_max_weight"], 0),
                     num(x.get("jk_p_vs_ew", float("nan")), 2), num(x.get("jk_p_vs_hist", float("nan")), 2)])
    out += [md_table(["Strategy / mu", "Return", "Volatility", "Sharpe", "Max DD", "Turnover", "Sharpe @25bps",
                      "Avg max weight", "JK p vs EW", "JK p vs hist"], rows), ""]
    ev_rows = [[LABELS[s], pct(portfolio["mean_annual_mu"][s]), pct(portfolio["mu_spread"][s]),
                str(e["max_sharpe_failed"]), str(e["flat_mu_guard"]), str(e["frontier_failed"])]
               for s, e in portfolio["events"].items()]
    out += ["Annualised mu fed to the optimizer (average level, and average spread across stocks in a month), and "
            "months where a fallback kept last month's target:", "",
            md_table(["mu source", "Mean annual mu", "Spread across stocks", "Max Sharpe failed", "Flat-mu guard",
                      "Frontier failed"], ev_rows), ""]

    out += ["## 5. Tuning diagnostics", "",
            f"- Ridge penalty chosen per origin: {infos['ridge_alpha'].value_counts().sort_index().to_dict()}.",
            f"- Blend weight `a` on the model, Ridge: mean {infos['blend_a_ridge'].mean():.2f}, "
            f"counts {infos['blend_a_ridge'].value_counts().sort_index().to_dict()}.",
            f"- Blend weight `a` on the model, GBT: mean {infos['blend_a_gbt'].mean():.2f}, "
            f"counts {infos['blend_a_gbt'].value_counts().sort_index().to_dict()}.",
            f"- Cross-sectional Ridge penalty per origin: "
            f"{infos['xs_ridge_alpha'].value_counts().sort_index().to_dict()}.",
            f"- Bayes-Stein intensity `w` (share moved to the minimum-variance mean): mean "
            f"{infos['bayes_stein_w'].mean():.2f}, range {infos['bayes_stein_w'].min():.2f} to "
            f"{infos['bayes_stein_w'].max():.2f}.",
            f"- Training rows per origin: {int(infos['train_rows'].min())} to {int(infos['train_rows'].max())} "
            f"(inner training {int(infos['inner_rows'].min())} to {int(infos['inner_rows'].max())}).", ""]

    hist_ic = metrics["hist_mean"]["mean_rank_ic"]
    hist_ms = tab["MaxSharpe|hist_mean"]
    out += ["## 6. Round 2 scoreboard against the historical mean", "",
            "Fixed before running: a method beats the current method on a test when it has lower squared "
            "error (R2 vs hist > 0), a higher mean rank IC, and a higher Max Sharpe Sharpe ratio (gross and after "
            "25 bps). Significance is shown separately.", ""]
    mark = lambda ok: "yes" if ok else "no"  # noqa: E731
    rows = []
    for m in ROUND2:
        x, p_ = metrics[m], tab[f"MaxSharpe|{m}"]
        rows.append([LABELS[m],
                     f"{mark(x['r2_vs_hist_mean'] > 0)} ({num(x['r2_vs_hist_mean'])})",
                     f"{mark(x['mean_rank_ic'] > hist_ic)} ({num(x['mean_rank_ic'])}, p {num(ic_p[m], 2)})",
                     f"{mark(p_['sharpe'] > hist_ms['sharpe'])} ({num(p_['sharpe'])}, JK p {num(p_['jk_p_vs_hist'], 2)})",
                     f"{mark(p_['sharpe_net_25bps'] > hist_ms['sharpe_net_25bps'])} ({num(p_['sharpe_net_25bps'])})"])
    out += [md_table(["Method", "Lower error", "Better ranking", "Max Sharpe: higher Sharpe",
                      "After 25 bps"], rows), "",
            f"Reference (historical mean): rank IC {num(hist_ic)}, Max Sharpe {num(hist_ms['sharpe'])}, "
            f"after 25 bps {num(hist_ms['sharpe_net_25bps'])}.", ""]

    out += ["## 7. Reading the results", ""]
    for m in ("ridge", "gbt", "blend_ridge", "blend_gbt", "momentum_12m") + ROUND2:
        x = metrics[m]
        verdict = "lower" if x["r2_vs_hist_mean"] > 0 else "higher"
        sig = "distinguishable from chance at 5%" if ic_p[m] < 0.05 else "not distinguishable from chance at 5%"
        out.append(f"- **{LABELS[m]}:** {verdict} squared error than the historical mean "
                   f"(R2 vs hist {num(x['r2_vs_hist_mean'])}); mean rank IC {num(x['mean_rank_ic'])}, "
                   f"{sig} (p = {num(ic_p[m])}).")
    ms_hist = tab["MaxSharpe|hist_mean"]["sharpe"]
    better = [s for s in MU_SOURCES[1:] if tab[f"MaxSharpe|{s}"]["sharpe"] > ms_hist]
    sig_better = [s for s in better if tab[f"MaxSharpe|{s}"]["jk_p_vs_hist"] < 0.05]
    out.append(f"- **Max Sharpe portfolios:** historical-mean mu gives Sharpe {num(ms_hist)}. "
               + (f"Higher with {', '.join(LABELS[s] for s in better)}; " if better else "No forecast mu beat it; ")
               + (f"significant at 5% for {', '.join(LABELS[s] for s in sig_better)}."
                  if sig_better else "none of the differences is significant at 5% (JK test)."))
    best = max((k for k in tab if k not in ("EW", "GMV")), key=lambda k: tab[k]["sharpe"])
    kind, _, src = best.partition("|")
    spread = portfolio["mu_spread"]
    out.append(f"- **Round 2: better forecasts, weaker Max Sharpe portfolios.** Their mu spread across stocks is "
               f"{', '.join(f'{pct(spread[m])} ({LABELS[m]})' for m in ROUND2)} against "
               f"{pct(spread['hist_mean'])} for the historical mean. Shrinking the spread is what lowers their "
               "error, but with smaller differences in mu the optimizer leans on the covariance and moves towards "
               f"GMV (Sharpe {num(tab['GMV']['sharpe'])} here), and concentrates less in the stocks that led this "
               "rally. A forecast can rank stocks better and still be worse optimizer input.")
    out.append(f"- **Equal weight** Sharpe is {num(tab['EW']['sharpe'])} and uses no estimate at all. The best "
               f"optimized strategy here is {kind} / {LABELS[src]} at {num(tab[best]['sharpe'])} "
               f"(JK p vs EW {num(tab[best]['jk_p_vs_ew'], 2)}), "
               + ("so no optimized strategy beat equal weight." if tab[best]["sharpe"] < tab["EW"]["sharpe"]
                  else "above equal weight."))
    hi = max(MU_SOURCES[1:], key=lambda s: tab[f"MaxSharpe|{s}"]["annual_turnover"])
    out.append(f"- **Turnover:** forecast mu changes month to month far more than a 504-day mean. Max Sharpe "
               f"turnover rises from {num(tab['MaxSharpe|hist_mean']['annual_turnover'], 2)} (historical mean) "
               f"to {num(tab[f'MaxSharpe|{hi}']['annual_turnover'], 2)} ({LABELS[hi]}) per year; the @25bps "
               "column shows what that costs.")
    edge = int((infos["ridge_alpha"] == max(infos["ridge_alpha"])).sum())
    out.append(f"- **Tuning:** Ridge chose its strongest penalty in {edge} of {len(infos)} months, and validation "
               f"put on average {infos['blend_a_ridge'].mean():.2f} (Ridge) and {infos['blend_a_gbt'].mean():.2f} "
               "(GBT) of the blend weight on the model. Both say the validation data mostly preferred little or no "
               "model signal.")
    out += [
        "",
        "### Caveats",
        "",
        f"- {n_dates} test months and 10 stocks give low statistical power: under pure chance the mean rank IC "
        "has a standard deviation of roughly 0.055, so a real but weak signal can look like noise and vice versa.",
        "- 21-day labels sampled daily overlap, so training rows are far from independent; the effective sample "
        "is closer to the number of months than the number of rows.",
        "- The test period (2023-2025) was dominated by a technology rally. Results may not carry over.",
        "- Better prediction error does not guarantee a better portfolio: the optimizer amplifies errors in mu.",
        "- The flat-mu guard and fallbacks keep last month's target; their counts are reported above.",
        "- Round 2 was designed after seeing round 1 on these same test months, so they are no longer fully "
        "untouched. The methods were fixed before being run and all are reported, but a claim that one beats the "
        "historical mean needs confirming on months none of this work has seen (for example 2026 data).",
        "",
    ]
    return "\n".join(out)


def main() -> None:
    prices = load_stock_prices()
    returns = calculate_daily_returns(prices)
    # Harness rebalance index t on returns == price position t (last known price).
    origins = list(range(FIRST_TRADE, len(returns), REBALANCE_EVERY))
    preds, infos = run_forecasts(prices, origins)

    scored = preds.dropna(subset=["actual"])
    metrics = {m: prediction_metrics(scored[m], scored["actual"], scored["hist_mean"]) for m in METHODS}
    ic_p = {m: ic_permutation_p(scored[m], scored["actual"]) for m in METHODS}
    stock_tables = {m: per_stock(scored[m], scored["actual"]) for m in METHODS}
    portfolio = run_portfolios(returns, preds, origins)

    OUT_DIR.mkdir(exist_ok=True)
    preds.to_csv(OUT_DIR / "predictions.csv", float_format="%.6f")
    infos.to_csv(OUT_DIR / "tuning.csv", index=False)
    (OUT_DIR / "results.json").write_text(json.dumps(
        {"prediction_metrics": metrics, "ic_permutation_p": ic_p, "portfolio": portfolio},
        indent=2, default=float))
    (OUT_DIR / "RESULTS.md").write_text(write_report(prices, preds, infos, metrics, ic_p, stock_tables, portfolio),
                                       encoding="utf-8")
    for key in ("EW", "GMV", "MaxSharpe|hist_mean", "MaxSharpe|ridge", "MaxSharpe|blend_ridge"):
        print(f"{key:24s} sharpe {portfolio['table'][key]['sharpe']:.3f}")
    print(f"Wrote {OUT_DIR / 'RESULTS.md'}")


if __name__ == "__main__":
    main()
