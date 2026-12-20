"""STRATEGY 001 — Momentum / trend following (experimental research model).

Default parameters are ILLUSTRATIVE conventions from the literature (50/200-day
moving averages, ~6-month lookback). They were NOT selected by optimising
historical returns. See docs/strategies/STRAT_001_momentum.md.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import Field, model_validator

from trading_system.indicators import core as ind
from trading_system.strategies.base import Strategy, StrategyParams, StrategySpec, register_strategy


class MomentumParams(StrategyParams):
    fast_window: int = Field(50, ge=2, description="Fast SMA window (bars)")
    slow_window: int = Field(200, ge=3, description="Slow SMA window (bars)")
    momentum_window: int = Field(126, ge=2, description="Time-series momentum lookback (bars)")
    use_momentum_filter: bool = Field(True, description="Require positive TS momentum")
    vol_target: float | None = Field(
        None, gt=0, le=1, description="Annualised volatility target; None = full weight"
    )
    vol_window: int = Field(20, ge=5, description="Window for realised volatility")
    max_weight: float = Field(1.0, gt=0, le=1)

    @model_validator(mode="after")
    def _windows(self) -> MomentumParams:
        if self.fast_window >= self.slow_window:
            raise ValueError("fast_window must be < slow_window")
        return self


@register_strategy
class MomentumTrendStrategy(Strategy):
    spec = StrategySpec(
        strategy_id="momentum_trend",
        name="STRAT-001 Momentum / Trend Following",
        family="momentum",
        description=(
            "Long when the fast SMA is above the slow SMA and (optionally) trailing "
            "time-series momentum is positive. Optional volatility targeting scales "
            "the weight by target_vol / realised_vol, capped at max_weight."
        ),
        hypothesis=(
            "Price trends persist over medium horizons (time-series momentum; "
            "Moskowitz, Ooi & Pedersen 2012), so being invested only during "
            "established up-trends may improve risk-adjusted returns vs buy-and-hold."
        ),
        required_columns=("close",),
        signal_rule="SMA(fast) > SMA(slow) AND momentum(window) > 0 at the close",
        exit_rule="Go flat when either condition fails at a close",
        limitations=(
            "Whipsaws in range-bound markets; lags trend reversals.",
            "Long-only: earns nothing in down-trends.",
            "Single-instrument; parameters illustrative, not optimised.",
        ),
    )
    Params = MomentumParams

    @property
    def warmup(self) -> int:
        p = self.params
        return max(p.slow_window, p.momentum_window + 1, p.vol_window + 1)

    def _compute(self, data: pd.DataFrame) -> pd.Series:
        p: MomentumParams = self.params  # type: ignore[assignment]
        close = data["close"]
        fast = ind.sma(close, p.fast_window)
        slow = ind.sma(close, p.slow_window)
        cond = fast > slow
        if p.use_momentum_filter:
            cond &= ind.momentum(close, p.momentum_window) > 0
        valid = fast.notna() & slow.notna()
        w = pd.Series(np.where(valid & cond, p.max_weight, 0.0), index=data.index)
        if p.vol_target is not None:
            vol = ind.rolling_volatility(close, p.vol_window)
            scale = (p.vol_target / vol).clip(upper=1.0)
            w = (w * scale).clip(upper=p.max_weight)
        w[~valid] = np.nan
        return w
