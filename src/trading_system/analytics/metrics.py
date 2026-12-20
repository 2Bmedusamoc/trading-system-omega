"""Standardised performance metrics.

Conventions (see docs/VALIDATION_PROTOCOL.md):
* Returns are simple daily returns of the NET equity curve (costs included).
* Annualisation uses ``periods_per_year`` (252 for daily bars).
* Sharpe = mean(r - rf_daily) / std(r, ddof=1) * sqrt(252). Risk-free default 0.
* Sortino uses downside deviation sqrt(mean(min(r - target, 0)^2)).
* Max drawdown is measured on the equity curve (peak-to-trough, fraction).
* A metric that cannot be computed reliably is returned as ``None`` together
  with a reason in ``MetricReport.notes``; it is never silently 0 or inf.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MIN_OBS_VOLATILITY = 20  # daily returns needed for vol / Sharpe / Sortino
MIN_OBS_ANNUALISE = 126  # ~6 months before CAGR / Calmar are reported
MIN_TRADES = 1


@dataclass
class MetricReport:
    values: dict[str, float | int | None] = field(default_factory=dict)
    notes: dict[str, str] = field(default_factory=dict)

    def __getitem__(self, key: str) -> float | int | None:
        return self.values[key]

    def to_series(self) -> pd.Series:
        return pd.Series(self.values, dtype="object")


def drawdown_series(equity: pd.Series) -> pd.Series:
    peak = equity.cummax()
    return equity / peak - 1.0


def compute_metrics(
    equity: pd.Series,
    *,
    round_trips: pd.DataFrame | None = None,
    fills: pd.DataFrame | None = None,
    weights: pd.Series | None = None,
    periods_per_year: int = 252,
    risk_free_annual: float = 0.0,
) -> MetricReport:
    rep = MetricReport()
    v, notes = rep.values, rep.notes
    equity = equity.dropna()
    r = equity.pct_change(fill_method=None).dropna()
    n_obs = len(r)
    v["n_bars"] = len(equity)
    v["n_return_obs"] = n_obs

    if len(equity) < 2:
        notes["all"] = "Fewer than 2 equity observations; no metric computed."
        return rep

    v["total_return"] = float(equity.iloc[-1] / equity.iloc[0] - 1.0)
    years = n_obs / periods_per_year
    if n_obs >= MIN_OBS_ANNUALISE and equity.iloc[-1] > 0:
        v["cagr"] = float((equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1.0)
    else:
        v["cagr"] = None
        notes["cagr"] = f"Needs >= {MIN_OBS_ANNUALISE} return observations (have {n_obs})."

    dd = drawdown_series(equity)
    v["max_drawdown"] = float(dd.min())

    if n_obs >= MIN_OBS_VOLATILITY:
        sd = float(r.std(ddof=1))
        v["annual_volatility"] = sd * math.sqrt(periods_per_year)
        rf_d = (1 + risk_free_annual) ** (1 / periods_per_year) - 1
        ex = r - rf_d
        if sd > 1e-12:
            v["sharpe"] = float(ex.mean() / sd * math.sqrt(periods_per_year))
        else:
            v["sharpe"] = None
            notes["sharpe"] = "Zero return volatility (e.g. never invested); Sharpe undefined."
        downside = np.sqrt(np.mean(np.minimum(ex.to_numpy(), 0.0) ** 2))
        if downside > 1e-12:
            v["sortino"] = float(ex.mean() / downside * math.sqrt(periods_per_year))
        else:
            v["sortino"] = None
            notes["sortino"] = "No downside deviation; Sortino undefined."
    else:
        for k in ("annual_volatility", "sharpe", "sortino"):
            v[k] = None
            notes[k] = f"Needs >= {MIN_OBS_VOLATILITY} return observations (have {n_obs})."

    if v.get("cagr") is not None and v["max_drawdown"] < -1e-12:
        v["calmar"] = float(v["cagr"] / abs(v["max_drawdown"]))
    else:
        v["calmar"] = None
        notes["calmar"] = "Requires CAGR and a non-zero drawdown."

    # Trade statistics (flat-to-flat round trips, net of costs)
    rt = round_trips if round_trips is not None else pd.DataFrame()
    n_trades = len(rt)
    v["n_trades"] = n_trades
    if n_trades >= MIN_TRADES:
        pnl = rt["pnl"].astype(float)
        wins, losses = pnl[pnl > 0], pnl[pnl <= 0]
        v["win_rate"] = float(len(wins) / n_trades)
        v["avg_win"] = float(wins.mean()) if len(wins) else None
        v["avg_loss"] = float(losses.mean()) if len(losses) else None
        v["expectancy"] = float(pnl.mean())
        gross_loss = float(-losses.sum())
        if gross_loss > 0:
            v["profit_factor"] = float(wins.sum() / gross_loss)
        else:
            v["profit_factor"] = None
            notes["profit_factor"] = "No losing trades; profit factor undefined (infinite)."
        if len(wins) == 0:
            notes["avg_win"] = "No winning trades."
        if len(losses) == 0:
            notes["avg_loss"] = "No losing trades."
        if n_trades < 30:
            notes["trade_stats"] = (
                f"Only {n_trades} closed trades: win rate / expectancy are statistically weak."
            )
    else:
        for k in ("win_rate", "avg_win", "avg_loss", "expectancy", "profit_factor"):
            v[k] = None
        notes["trade_stats"] = "No closed round-trip trades."

    # Turnover & exposure
    f = fills if fills is not None else pd.DataFrame()
    v["n_fills"] = len(f)
    if len(f) and years > 0:
        traded = float(f["notional"].abs().sum())
        v["annual_turnover"] = traded / float(equity.mean()) / years
        v["total_costs"] = float((f["commission"] + f["impact_cost"]).sum())
        v["costs_pct_initial"] = v["total_costs"] / float(equity.iloc[0])
    else:
        v["annual_turnover"] = 0.0
        v["total_costs"] = 0.0
        v["costs_pct_initial"] = 0.0
    if weights is not None and len(weights.dropna()):
        w = weights.dropna()
        v["time_in_market"] = float((w > 1e-9).mean())
        v["avg_exposure"] = float(w.mean())
    return rep


ORDER = [
    "total_return",
    "cagr",
    "annual_volatility",
    "sharpe",
    "sortino",
    "max_drawdown",
    "calmar",
    "n_trades",
    "win_rate",
    "profit_factor",
    "avg_win",
    "avg_loss",
    "expectancy",
    "annual_turnover",
    "time_in_market",
    "avg_exposure",
    "n_fills",
    "total_costs",
    "costs_pct_initial",
    "n_bars",
]


def metrics_table(reports: dict[str, MetricReport]) -> pd.DataFrame:
    """Side-by-side comparison (rows = metrics, columns = runs)."""
    df = pd.DataFrame({k: r.to_series() for k, r in reports.items()})
    order = [m for m in ORDER if m in df.index] + [m for m in df.index if m not in ORDER]
    return df.loc[order]
