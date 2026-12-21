"""Return datasets used by the robustness study.

Two sources are supported, both read from local files only:

* Kenneth R. French data library: daily value-weighted industry portfolio
  returns and the daily one-month T-bill rate. The raw CSV files are parsed by
  ``parse_french_csv``; ``scripts`` in ``experiments/robust_claims`` fetch them
  explicitly and freeze a Parquet snapshot with checksums. Industry portfolios
  have no survivorship bias at the asset level, which the ten-stock system
  dataset (chosen with hindsight) cannot offer.
* The frozen ten-stock dataset of the FinanceAI baseline, loaded through
  ``src.data_loader`` and converted with ``src.returns`` so that the system's
  own return definition is reused unchanged.

All returns are simple daily returns in decimals (0.01 = 1%).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
EXTERNAL_DIR = REPO_ROOT / "data" / "external" / "french"
MISSING_CODES = (-99.99, -999.0)


@dataclass(frozen=True)
class ReturnPanel:
    """Daily simple returns of the assets plus the daily risk-free return."""

    name: str
    returns: pd.DataFrame  # index: DatetimeIndex 'Date'; columns: assets
    rf_daily: pd.Series  # same index, decimal daily risk-free return

    def __post_init__(self) -> None:
        if not self.returns.index.equals(self.rf_daily.index):
            raise ValueError("Returns and risk-free series must share one index.")
        if self.returns.isna().any().any() or self.rf_daily.isna().any():
            raise ValueError("Return panel must not contain missing values.")
        values = self.returns.to_numpy()
        if not np.isfinite(values).all():
            raise ValueError("Return panel must contain only finite values.")
        if (values <= -1.0).any():
            raise ValueError("Simple returns must be greater than -100%.")
        if not self.returns.index.is_monotonic_increasing or self.returns.index.has_duplicates:
            raise ValueError("Return panel dates must be strictly increasing.")

    @property
    def assets(self) -> tuple[str, ...]:
        return tuple(str(c) for c in self.returns.columns)

    def slice(self, start: str | None = None, end: str | None = None) -> "ReturnPanel":
        r = self.returns.loc[start:end]
        return ReturnPanel(self.name, r, self.rf_daily.loc[r.index])


def parse_french_csv(text: str, section: str = "Average Value Weighted Returns -- Daily") -> pd.DataFrame:
    """Parse one section of a French data-library CSV into decimal returns.

    The files hold several blocks, each introduced by a title line and a header
    line starting with a comma. Values are percentages; -99.99 and -999 mark
    missing data, which are kept as NaN for the caller to reject or drop.
    """
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == section)
    except StopIteration as error:
        raise ValueError(f"Section {section!r} not found.") from error
    header_index = start + 1
    block = [lines[header_index]]
    for line in lines[header_index + 1:]:
        stripped = line.strip()
        if not stripped or not stripped[:8].isdigit():
            break
        block.append(line)
    frame = pd.read_csv(io.StringIO("\n".join(block)), index_col=0)
    frame.columns = [c.strip() for c in frame.columns]
    frame = frame.loc[:, [c for c in frame.columns if c]]
    frame.index = pd.to_datetime(frame.index.astype(str), format="%Y%m%d")
    frame.index.name = "Date"
    frame = frame.astype(float)
    frame = frame.mask(frame.isin(MISSING_CODES))
    return frame / 100.0


def parse_french_factors(text: str) -> pd.Series:
    """Daily risk-free rate (decimal) from F-F_Research_Data_Factors_daily.csv."""
    lines = text.splitlines()
    header_index = next(i for i, line in enumerate(lines) if line.replace(" ", "").startswith(",Mkt-RF"))
    block = [lines[header_index]]
    for line in lines[header_index + 1:]:
        stripped = line.strip()
        if not stripped or not stripped[:8].isdigit():
            break
        block.append(line)
    frame = pd.read_csv(io.StringIO("\n".join(block)), index_col=0)
    frame.columns = [c.strip() for c in frame.columns]
    frame.index = pd.to_datetime(frame.index.astype(str), format="%Y%m%d")
    frame.index.name = "Date"
    return frame["RF"].astype(float) / 100.0


def load_french_panel(name: str = "ff10", directory: Path = EXTERNAL_DIR,
                      start: str = "1990-01-01", end: str | None = None) -> ReturnPanel:
    """Load a frozen French industry panel written by the acquisition script."""
    path = Path(directory) / f"{name}_daily.parquet"
    if not path.is_file():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m experiments.robust_claims.fetch_french` explicitly."
        )
    frame = pd.read_parquet(path)
    rf = frame.pop("RF")
    panel = ReturnPanel(name, frame, rf)
    return panel.slice(start, end)


def load_system_panel(risk_free_rate: float | None = None) -> ReturnPanel:
    """The FinanceAI frozen ten-stock dataset as a return panel.

    The system uses a constant annual risk-free rate (src.config.RISK_FREE_RATE);
    it is spread evenly over trading days so that annualising recovers it.
    """
    from src.config import RISK_FREE_RATE, TRADING_DAYS
    from src.data_loader import load_stock_prices
    from src.returns import calculate_daily_returns

    rate = RISK_FREE_RATE if risk_free_rate is None else risk_free_rate
    returns = calculate_daily_returns(load_stock_prices())
    rf = pd.Series(rate / TRADING_DAYS, index=returns.index, name="RF")
    return ReturnPanel("system10", returns, rf)
