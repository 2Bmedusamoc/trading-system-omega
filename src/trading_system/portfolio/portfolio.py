"""Virtual (simulated) portfolio bookkeeping.

Long-only, zero leverage: cash can never go negative and positions can never be
short. Any attempt raises immediately, which the backtester converts into a
circuit-breaker halt with diagnostics.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

import pandas as pd

from trading_system.core.errors import CircuitBreakerTripped

EPS = 1e-9


@dataclass(frozen=True)
class Fill:
    """One simulated execution. Never sent anywhere."""

    timestamp: pd.Timestamp
    instrument: str
    side: Literal["buy", "sell"]
    quantity: float
    reference_price: float  # bar open before simulated costs
    fill_price: float  # after hypothetical spread + slippage
    commission: float
    decision_timestamp: pd.Timestamp

    @property
    def notional(self) -> float:
        return self.quantity * self.fill_price

    @property
    def impact_cost(self) -> float:
        return abs(self.fill_price - self.reference_price) * self.quantity

    def as_dict(self) -> dict:
        d = asdict(self)
        d["notional"] = self.notional
        d["impact_cost"] = self.impact_cost
        return d


@dataclass
class VirtualPortfolio:
    initial_capital: float
    cash: float = field(init=False)
    positions: dict[str, float] = field(default_factory=dict)
    fills: list[Fill] = field(default_factory=list)
    total_commission: float = 0.0
    total_impact_cost: float = 0.0
    total_interest: float = 0.0

    def __post_init__(self) -> None:
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        self.cash = float(self.initial_capital)

    def quantity(self, instrument: str) -> float:
        return self.positions.get(instrument, 0.0)

    def market_value(self, prices: dict[str, float]) -> float:
        return sum(q * prices[i] for i, q in self.positions.items() if q)

    def equity(self, prices: dict[str, float]) -> float:
        return self.cash + self.market_value(prices)

    def accrue_interest(self, rate_per_bar: float) -> float:
        """Credit simulated interest on positive cash (no borrowing in this scope)."""
        if rate_per_bar <= 0 or self.cash <= 0:
            return 0.0
        interest = self.cash * rate_per_bar
        self.cash += interest
        self.total_interest += interest
        return interest

    def apply_fill(self, fill: Fill) -> None:
        if fill.quantity <= 0:
            raise ValueError("fill quantity must be positive")
        if fill.side == "buy":
            cost = fill.notional + fill.commission
            if cost > self.cash + EPS:
                raise CircuitBreakerTripped(
                    "cash_constraint",
                    {"timestamp": str(fill.timestamp), "cash": self.cash, "required": cost},
                )
            self.cash -= cost
            self.positions[fill.instrument] = self.quantity(fill.instrument) + fill.quantity
        else:
            held = self.quantity(fill.instrument)
            if fill.quantity > held + EPS:
                raise CircuitBreakerTripped(
                    "short_sale_blocked",
                    {"timestamp": str(fill.timestamp), "held": held, "sell": fill.quantity},
                )
            self.cash += fill.notional - fill.commission
            remaining = held - fill.quantity
            self.positions[fill.instrument] = 0.0 if abs(remaining) < EPS else remaining
        self.total_commission += fill.commission
        self.total_impact_cost += fill.impact_cost
        self.fills.append(fill)
