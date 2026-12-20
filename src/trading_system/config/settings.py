"""Configuration models.

All cost and execution values are *hypotheses* chosen by the researcher. They
are never observed market data and must be reported alongside every result.
Risk limits live here, outside of strategies: a strategy cannot change them.
"""

from __future__ import annotations

import tomllib
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CostModel(_Frozen):
    """Hypothetical transaction costs (all in basis points of traded notional)."""

    commission_bps: float = Field(5.0, ge=0, description="Simulated commission, bps of notional")
    min_commission: float = Field(0.0, ge=0, description="Simulated minimum commission per fill")
    spread_bps: float = Field(5.0, ge=0, description="Hypothetical full bid/ask spread, bps")
    slippage_bps: float = Field(5.0, ge=0, description="Hypothetical additional slippage, bps")

    @property
    def one_way_price_impact_bps(self) -> float:
        """Half-spread plus slippage, applied against the trader on each fill."""
        return self.spread_bps / 2.0 + self.slippage_bps


class ExecutionModel(_Frozen):
    """How simulated orders are filled."""

    signal_timing: Literal["close"] = "close"
    fill_timing: Literal["next_open"] = "next_open"
    allow_fractional_shares: bool = False
    max_participation_of_volume: float | None = Field(
        0.10, gt=0, le=1, description="Cap simulated fill size to this fraction of bar volume"
    )
    rebalance_threshold: float = Field(
        0.01, ge=0, le=1, description="Ignore target-weight changes smaller than this"
    )


class RiskLimits(_Frozen):
    """Independent risk limits. Long-only, no leverage in the current scope."""

    max_position_weight: float = Field(1.0, gt=0, le=1)
    max_gross_exposure: float = Field(1.0, gt=0, le=1)
    min_cash_weight: float = Field(0.0, ge=0, lt=1)
    max_drawdown_halt: float | None = Field(
        None, gt=0, lt=1, description="Halt simulation if drawdown exceeds this (e.g. 0.5)"
    )
    max_daily_orders: int = Field(1, ge=1, description="Per instrument, duplicate-order guard")
    halt_on_invalid_data: bool = True


class BacktestConfig(_Frozen):
    """Full specification of one simulation run."""

    strategy_id: str
    strategy_params: dict[str, Any] = Field(default_factory=dict)
    dataset_id: str | None = None
    start: date | None = None
    end: date | None = None
    initial_capital: float = Field(100_000.0, gt=0)
    cash_rate_annual: float = Field(
        0.0, ge=0, le=0.25, description="Hypothetical interest earned on idle cash (annual)"
    )
    costs: CostModel = Field(default_factory=CostModel)
    execution: ExecutionModel = Field(default_factory=ExecutionModel)
    risk: RiskLimits = Field(default_factory=RiskLimits)
    benchmarks: tuple[str, ...] = ("cash", "buy_and_hold")
    random_seed: int | None = None
    hypothesis: str = ""
    notes: str = ""

    @model_validator(mode="after")
    def _check_dates(self) -> BacktestConfig:
        if self.start and self.end and self.start >= self.end:
            raise ValueError("start must be before end")
        return self


def load_backtest_config(path: str | Path) -> BacktestConfig:
    """Load a TOML experiment configuration."""
    with Path(path).open("rb") as fh:
        raw = tomllib.load(fh)
    return BacktestConfig.model_validate(raw)
