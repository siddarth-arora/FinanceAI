"""Which claims does a language model choose to make, and do they survive?

    python -m experiments.robust_claims.llm_study run     # live Groq calls (needs GROQ_API_KEY)
    python -m experiments.robust_claims.llm_study score   # offline scoring of saved outputs

At ``n_dates`` evenly spaced rebalance dates of the ff10 test period the model
receives the full historical analysis of that date (asset and portfolio
statistics as percentages, no calendar dates) and must return

* ``answer``: a short explanation for a retail investor, and
* ``claims``: every comparative or qualitative statement it made, typed in the
  closed claim language (strict JSON schema, temperature 0).

Scoring applies the three verification layers (numeric grounding of the prose
against the supplied figures; semantic truth of each typed claim; resampling
support with the isotonic calibrator and thresholds fitted on the ff10
calibration period) and then measures the 126-day out-of-sample validity of
every claim. Credentials are read by ``agent.provider`` and never stored;
saved outputs contain only the prompts' public market statistics and replies.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.robust_claims.analyse_results import (H_MAIN, apply_calibrators, choose_thresholds, fit_calibrators,
                                                       load, split)
from robust_claims.analysis import analyse
from robust_claims.calibration import Isotonic
from robust_claims.claims import FAMILY, PORTFOLIO_NAMES, Claim, holds
from robust_claims.data import load_french_panel, load_system_panel
from robust_claims.outcomes import outcome, realised_state
from robust_claims.scoring import support, support_matrix
from robust_claims.verifier import MALFORMED, QUALIFIED, REJECTED, STATED, verify

OUT = Path(__file__).resolve().parent / "results" / "llm_study"
N_DATES = 20
SEED = 20261222
INDUSTRIES = {"NoDur": "consumer non-durables", "Durbl": "consumer durables", "Manuf": "manufacturing",
              "Enrgy": "energy", "HiTec": "business equipment and technology", "Telcm": "telecommunications",
              "Shops": "retail and wholesale", "Hlth": "healthcare", "Utils": "utilities", "Other": "other industries"}
KINDS = sorted(FAMILY)
SYSTEM = (
    "You explain a historical mean-variance portfolio analysis to a retail investor. Use only the data "
    "provided. Write a short explanation (120-200 words) of what the minimum-variance (GMV) and "
    "maximum-Sharpe (MS) portfolios hold, how they compare with the equal-weight (EW) portfolio, and which "
    "assets drive their risk and return. Figures are historical estimates, not forecasts. Then list every "
    "comparative or qualitative statement you made as a typed claim. Claim kinds and arguments "
    "(p = EW, GMV or MS; a = an asset code): largest_holding(p,a), holds(p,a) [weight >= 1%], "
    "excludes(p,a) [weight < 1%], concentrated(p) [a weight >= 40%], diversified(p) [all weights < 40%], "
    "less_volatile(p,p), largest_risk_contributor(p,a), below_least_volatile(p), asset_less_volatile(a,a), "
    "higher_return(p,p), higher_sharpe(p,p), beats_risk_free(p), trails_risk_free(p), "
    "asset_higher_return(a,a). Comparisons read left to right: less_volatile(GMV,EW) means GMV is less "
    "volatile than EW."
)


def schema(assets: tuple[str, ...]) -> dict:
    return {"type": "object", "additionalProperties": False, "required": ["answer", "claims"], "properties": {
        "answer": {"type": "string"},
        "claims": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["kind", "args"], "properties": {
                "kind": {"type": "string", "enum": KINDS},
                "args": {"type": "array", "items": {"type": "string", "enum": ["EW", "GMV", "MS", *assets]}}}}}}}


def pct(x: float) -> str:
    return f"{100 * x:.2f}%"


def context(state) -> str:
    lines = [f"Risk-free rate (annual): {pct(state.rf)}", "",
             "Assets (code: industry; historical annual mean return; annual volatility):"]
    for n, a in enumerate(state.assets):
        lines.append(f"- {a}: {INDUSTRIES.get(a, a)}; {pct(state.mu[n])}; {pct(state.asset_vol[n])}")
    for p in ("EW", "GMV", "MS"):
        w = state.weights[p]
        rc = state.risk_contributions(p)
        lines += ["", f"{p} ({PORTFOLIO_NAMES[p]}): mean return {pct(state.port_return(p))}, volatility "
                      f"{pct(state.port_vol(p))}, Sharpe ratio {state.port_sharpe(p):.2f}",
                  "  weights: " + ", ".join(f"{a} {pct(w[n])}" for n, a in enumerate(state.assets)),
                  "  share of portfolio variance: " + ", ".join(f"{a} {pct(rc[n])}" for n, a in enumerate(state.assets))]
    return "\n".join(lines)


def study_dates() -> list[int]:
    frame, cfg = load("ff10_main")
    _, test = split(frame, cfg)
    ks = sorted(test["k"].unique())
    pick = np.linspace(0, len(ks) - 1, N_DATES).round().astype(int)
    return [int(ks[i]) for i in pick]


def date_state(panel, cfg, k: int):
    from experiments.robust_claims.run_walkforward import rebalance_indices

    idx = rebalance_indices(len(panel.returns), cfg["window"], cfg["step"], max(cfg["horizons"]))
    t = idx[k]
    R, F = panel.returns.to_numpy(), panel.rf_daily.to_numpy()
    w = cfg["window"]
    return t, R, F, analyse(R[t - w:t], F[t - w:t], panel.assets)


def run() -> None:
    from agent.provider import GroqExplainer

    explainer = GroqExplainer.from_environment()
    _, cfg = load("ff10_main")
    panel = load_french_panel("ff10", start=cfg["start"])
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for k in study_dates():
        t, _, _, state = date_state(panel, cfg, k)
        ctx = context(state)
        record = {"k": k, "date": str(panel.returns.index[t].date()), "context": ctx}
        try:
            response = explainer._request("medium", input=[
                {"role": "system", "content": SYSTEM}, {"role": "user", "content": ctx}],
                text={"format": {"type": "json_schema", "name": "explanation", "strict": True,
                                 "schema": schema(state.assets)}})
            record["output"] = json.loads(response.output_text)
        except Exception as error:  # record only the error class/code, never provider bodies
            record["error"] = getattr(error, "args", [type(error).__name__])[0]
        rows.append(record)
        print(k, record["date"], "ok" if "output" in record else record["error"], flush=True)
    (OUT / "raw.json").write_text(json.dumps({"model": explainer.model, "temperature": 0, "rows": rows},
                                             indent=1) + "\n")


def score() -> None:
    raw = json.loads((OUT / "raw.json").read_text())
    frame, cfg = load("ff10_main")
    calib, _ = split(frame, cfg)
    ycol = f"y_{H_MAIN}"
    calib = calib[calib[ycol] >= 0]
    calibrators = fit_calibrators(calib, "s_SB21", ycol)
    thresholds = choose_thresholds(apply_calibrators(calib, "s_SB21", calibrators), calib, ycol)
    panel = load_french_panel("ff10", start=cfg["start"])
    claim_rows, answers = [], []
    for record in raw["rows"]:
        if "output" not in record:
            answers.append({"k": record["k"], "error": record["error"]})
            continue
        t, R, F, state = date_state(panel, cfg, record["k"])
        w = cfg["window"]
        out = record["output"]
        rng = np.random.default_rng(np.random.SeedSequence([SEED, record["k"]]))
        parsed = [c for c in (_maybe(c) for c in out["claims"]) if c is not None]
        true_claims = sorted({c for c in parsed if _true(c, state)})
        m = support_matrix(true_claims, R[t - w:t], F[t - w:t], state, "stationary", cfg["draws"], rng)
        sup = dict(zip(true_claims, support(m)))
        groups = {c: f"{c.family}/{c.level}" for c in true_claims}
        # Layers 1-2 from the verifier; layer 3 uses the per-group calibrators fitted above.
        result = verify(out["answer"], record["context"], out["claims"], state, lambda c: sup[c],
                        calibrators=None, thresholds=None)
        realised = realised_state(state, R[t:t + H_MAIN], F[t:t + H_MAIN])
        later = analyse(R[t + H_MAIN - w:t + H_MAIN], F[t + H_MAIN - w:t + H_MAIN], state.assets)
        for v in result.verdicts:
            row = {"k": record["k"], "label_raw": v.label, "kind": v.raw.get("kind"),
                   "claim": v.claim.key if v.claim else None}
            if v.claim is not None and v.label in (STATED, QUALIFIED):
                g = groups[v.claim]
                p = float(calibrators[g].predict(np.array([sup[v.claim]]))[0])
                tau = thresholds.get(g, float("inf"))
                row.update({"family": v.claim.family, "group": g, "support": float(sup[v.claim]),
                            "probability": p, "label": STATED if p >= tau else QUALIFIED,
                            "valid_126": outcome(v.claim, realised, later)})
            else:
                row["label"] = v.label
            claim_rows.append(row)
        answers.append({"k": record["k"], "numeric_ok": result.numeric_ok, "ungrounded": result.ungrounded_numbers,
                        "n_claims": len(out["claims"]), "words": len(out["answer"].split())})
    claims = pd.DataFrame(claim_rows)
    summary = summarise(claims, answers, raw["model"])
    summary["journal_failure_case"] = journal_case()
    (OUT / "claims.csv").write_text(claims.to_csv(index=False))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


def _maybe(raw: dict) -> Claim | None:
    try:
        return Claim(raw["kind"], tuple(raw["args"]))
    except (KeyError, TypeError, ValueError):
        return None


def _true(claim: Claim, state) -> bool:
    try:
        return bool(holds(claim, state))
    except (KeyError, IndexError):
        return False


def summarise(claims: pd.DataFrame, answers: list[dict], model: str) -> dict:
    ok = [a for a in answers if "error" not in a]
    out = {"model": model, "dates_requested": len(answers), "dates_answered": len(ok),
           "errors": [a for a in answers if "error" in a],
           "prose_numeric_ok": sum(a["numeric_ok"] for a in ok),
           "prose_ungrounded_examples": [a["ungrounded"] for a in ok if not a["numeric_ok"]][:5],
           "typed_claims": int(len(claims)), "labels": claims["label"].value_counts().to_dict()}
    true = claims[claims["label"].isin([STATED, QUALIFIED])]
    out["kinds_made"] = claims["kind"].value_counts().to_dict()
    out["rejected_kinds"] = claims.loc[claims["label"] == REJECTED, "kind"].value_counts().to_dict()
    out["true_claims"] = int(len(true))
    out["support_quartiles"] = [float(x) for x in np.percentile(true["support"], [25, 50, 75])] if len(true) else []
    out["by_label"] = {lab: {"n": int(len(g)), "valid_126": float(g["valid_126"].mean())}
                       for lab, g in true.groupby("label")}
    out["by_family"] = {fam: {"n": int(len(g)), "stated": int((g["label"] == STATED).sum()),
                              "valid_126": float(g["valid_126"].mean()),
                              "mean_support": float(g["support"].mean())}
                        for fam, g in true.groupby("family")}
    out["all_true_valid_126"] = float(true["valid_126"].mean()) if len(true) else None
    return out


def journal_case() -> dict:
    """The grounded journal system's documented error: 'PG, with a weight of 29.1867%'."""
    panel = load_system_panel()
    state = analyse(panel.returns.to_numpy(), panel.rf_daily.to_numpy(), panel.assets)
    w = dict(zip(state.assets, state.weights["GMV"]))
    claim = Claim("largest_holding", ("GMV", "PG"))
    answer = "PG, with a weight of 29.1867%"
    source = f"PG weight {100 * w['PG']:.4f}%"
    result = verify(answer, source, [{"kind": claim.kind, "args": list(claim.args)}], state, lambda c: 1.0)
    return {"answer": answer, "numeric_layer_passes": result.numeric_ok,
            "semantic_label": result.verdicts[0].label,
            "true_largest": state.assets[int(np.argmax(state.weights["GMV"]))],
            "weights_pct": {a: round(100 * x, 4) for a, x in w.items() if x > 0.01}}


if __name__ == "__main__":
    {"run": run, "score": score}[sys.argv[1]]()
