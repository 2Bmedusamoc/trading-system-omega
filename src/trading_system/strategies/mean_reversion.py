"""STRATEGY 002 — Mean reversion on a rolling z-score (experimental research model).

Default parameters (20-bar window, enter at z <= -2, exit at z >= 0) mirror the
textbook Bollinger-band convention. They are ILLUSTRATIVE, not optimised.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import Field, model_validator

from trading_system.indicators import core as ind
from trading_system.strategies.base import Strategy, StrategyParams, StrategySpec, register_strategy


class MeanReversionParams(StrategyParams):
    window: int = Field(20, ge=5, description="Rolling window for mean / std")
    entry_z: float = Field(-2.0, lt=0, description="Enter long when z-score <= entry_z")
    exit_z: float = Field(0.0, description="Exit when z-score >= exit_z")
    max_holding_bars: int | None = Field(20, ge=1, description="Time stop; None disables")
    trend_filter_window: int | None = Field(
        None, ge=10, description="If set, only enter when close > SMA(trend_filter_window)"
    )
    weight: float = Field(1.0, gt=0, le=1)

    @model_validator(mode="after")
    def _levels(self) -> MeanReversionParams:
        if self.exit_z <= self.entry_z:
            raise ValueError("exit_z must be greater than entry_z")
        return self


@register_strategy
class MeanReversionZScoreStrategy(Strategy):
    spec = StrategySpec(
        strategy_id="mean_reversion_zscore",
        name="STRAT-002 Mean Reversion (Z-Score / Bollinger)",
        family="mean_reversion",
        description=(
            "Long when the close falls entry_z rolling standard deviations below its "
            "rolling mean; exit when it reverts to exit_z or after max_holding_bars."
        ),
        hypothesis=(
            "Short-horizon deviations from a rolling statistical reference partially "
            "revert (short-term reversal effect), so buying statistically oversold "
            "closes may earn a positive expectancy net of costs."
        ),
        required_columns=("close",),
        signal_rule="z = (close - SMA(window)) / STD(window); enter if z <= entry_z",
        exit_rule="Exit if z >= exit_z or holding time exceeds max_holding_bars",
        limitations=(
            "Catches falling knives in persistent down-trends (no stop-loss by default).",
            "Sensitive to transaction costs because of frequent trades.",
            "Single-instrument; parameters illustrative, not optimised.",
        ),
    )
    Params = MeanReversionParams

    @property
    def warmup(self) -> int:
        p = self.params
        return max(p.window, p.trend_filter_window or 0)

    def _compute(self, data: pd.DataFrame) -> pd.Series:
        p: MeanReversionParams = self.params  # type: ignore[assignment]
        close = data["close"]
        z = ind.zscore(close, p.window).to_numpy()
        trend_ok = (
            (close > ind.sma(close, p.trend_filter_window)).to_numpy()
            if p.trend_filter_window
            else np.ones(len(close), dtype=bool)
        )
        out = np.zeros(len(close))
        in_pos = False
        held = 0
        # Sequential state machine: each step uses only z[t] (itself trailing).
        for t in range(len(close)):
            zt = z[t]
            if np.isnan(zt):
                in_pos, held = False, 0
                out[t] = 0.0
                continue
            if in_pos:
                held += 1
                time_stop = p.max_holding_bars is not None and held >= p.max_holding_bars
                if zt >= p.exit_z or time_stop:
                    in_pos, held = False, 0
            elif zt <= p.entry_z and trend_ok[t]:
                in_pos, held = True, 0
            out[t] = p.weight if in_pos else 0.0
        w = pd.Series(out, index=data.index)
        w.iloc[: p.window - 1] = np.nan
        return w
