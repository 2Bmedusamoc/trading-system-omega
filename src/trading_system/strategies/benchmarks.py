"""Reference benchmarks evaluated under the same engine, costs and dates."""

from __future__ import annotations

import numpy as np
import pandas as pd
from pydantic import Field

from trading_system.indicators import core as ind
from trading_system.strategies.base import Strategy, StrategyParams, StrategySpec, register_strategy


@register_strategy
class CashBenchmark(Strategy):
    spec = StrategySpec(
        strategy_id="cash",
        name="Benchmark: Cash / No Position",
        family="benchmark",
        description="Never invested. Equity stays at initial capital (no interest modelled).",
        hypothesis="Null reference: zero market exposure.",
        signal_rule="Always 0",
        exit_rule="n/a",
        status="benchmark",
        is_benchmark=True,
    )

    def _compute(self, data: pd.DataFrame) -> pd.Series:
        return pd.Series(0.0, index=data.index)


@register_strategy
class BuyAndHoldBenchmark(Strategy):
    spec = StrategySpec(
        strategy_id="buy_and_hold",
        name="Benchmark: Buy and Hold",
        family="benchmark",
        description="Fully invested from the first decision bar, bought at the next open.",
        hypothesis="Passive exposure reference.",
        signal_rule="Always 1",
        exit_rule="Never",
        status="benchmark",
        is_benchmark=True,
    )

    def _compute(self, data: pd.DataFrame) -> pd.Series:
        return pd.Series(1.0, index=data.index)


class SimpleMomentumParams(StrategyParams):
    lookback: int = Field(252, ge=2)


@register_strategy
class SimpleMomentumBenchmark(Strategy):
    spec = StrategySpec(
        strategy_id="simple_momentum",
        name="Benchmark: Simple 12-month Momentum",
        family="benchmark",
        description="Invested when the trailing 12-month return is positive, else flat.",
        hypothesis="Naive time-series momentum reference.",
        signal_rule="close_t / close_{t-lookback} - 1 > 0",
        exit_rule="Flat when the trailing return is <= 0",
        status="benchmark",
        is_benchmark=True,
    )
    Params = SimpleMomentumParams

    @property
    def warmup(self) -> int:
        return self.params.lookback  # type: ignore[attr-defined]

    def _compute(self, data: pd.DataFrame) -> pd.Series:
        mom = ind.rolling_return(data["close"], self.params.lookback)  # type: ignore[attr-defined]
        w = pd.Series(np.where(mom > 0, 1.0, 0.0), index=data.index)
        w[mom.isna()] = np.nan
        return w
