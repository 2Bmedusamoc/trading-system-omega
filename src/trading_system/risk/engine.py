"""Independent risk engine.

Sits between the strategy's requested target weight and the simulated order.
It can reduce (never increase) exposure, reject duplicate orders, and halt the
simulation (circuit breaker) with a diagnostic when invariants are violated.
Limits come from ``RiskLimits`` in the run configuration and are frozen.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from trading_system.config.settings import RiskLimits
from trading_system.core.errors import CircuitBreakerTripped


@dataclass(frozen=True)
class RiskEvent:
    timestamp: str
    kind: str  # "adjusted" | "rejected" | "warning" | "halt"
    rule: str
    detail: str


@dataclass(frozen=True)
class RiskDecision:
    requested_weight: float
    approved_weight: float
    events: tuple[RiskEvent, ...] = ()


@dataclass
class RiskEngine:
    limits: RiskLimits
    events: list[RiskEvent] = field(default_factory=list)
    peak_equity: float = 0.0
    _orders_today: dict[tuple[str, str], int] = field(default_factory=dict)
    _emergency_stop: str | None = None

    # ----------------------------------------------------------------- controls
    def emergency_stop(self, reason: str) -> None:
        """Manual kill switch: the next check halts the simulation."""
        self._emergency_stop = reason

    def _halt(self, ts: pd.Timestamp, rule: str, diagnostic: dict[str, Any]) -> None:
        ev = RiskEvent(str(ts), "halt", rule, str(diagnostic))
        self.events.append(ev)
        raise CircuitBreakerTripped(rule, {"timestamp": str(ts), "rule": rule, **diagnostic})

    # ----------------------------------------------------------------- per-bar checks
    def check_bar(self, ts: pd.Timestamp, bar: pd.Series) -> bool:
        """Data-quality gate for one bar. Returns False if the bar is unusable."""
        vals = bar[["open", "high", "low", "close"]].to_numpy(dtype=float)
        ok = (
            np.isfinite(vals).all()
            and (vals > 0).all()
            and bar["high"] >= max(bar["open"], bar["close"], bar["low"])
            and bar["low"] <= min(bar["open"], bar["close"], bar["high"])
            and math.isfinite(float(bar["volume"]))
            and bar["volume"] >= 0
        )
        if not ok:
            if self.limits.halt_on_invalid_data:
                self._halt(ts, "invalid_data", {"bar": bar.to_dict()})
            self.events.append(RiskEvent(str(ts), "warning", "invalid_data", "bar skipped"))
        return bool(ok)

    def monitor(
        self,
        ts: pd.Timestamp,
        *,
        equity: float,
        cash: float,
        positions: dict[str, float],
        prices: dict[str, float],
    ) -> None:
        """Portfolio-state invariants checked at every close."""
        if self._emergency_stop:
            self._halt(ts, "emergency_stop", {"reason": self._emergency_stop})
        if not (math.isfinite(equity) and math.isfinite(cash)):
            self._halt(ts, "non_finite_state", {"equity": equity, "cash": cash})
        if cash < -1e-6:
            self._halt(ts, "negative_cash", {"cash": cash})
        for inst, q in positions.items():
            if q < -1e-9:
                self._halt(ts, "short_position", {"instrument": inst, "quantity": q})
        recomputed = cash + sum(q * prices[i] for i, q in positions.items())
        if abs(recomputed - equity) > 1e-6 * max(1.0, abs(equity)):
            self._halt(ts, "inconsistent_state", {"equity": equity, "recomputed": recomputed})
        if equity > 0:
            gross = sum(abs(q * prices[i]) for i, q in positions.items()) / equity
            if gross > self.limits.max_gross_exposure + 0.05:
                # Price drift can push exposure slightly over target; 5% tolerance.
                self.events.append(
                    RiskEvent(str(ts), "warning", "gross_exposure_drift", f"gross={gross:.3f}")
                )
        self.peak_equity = max(self.peak_equity, equity)
        if self.limits.max_drawdown_halt is not None and self.peak_equity > 0:
            dd = 1.0 - equity / self.peak_equity
            if dd > self.limits.max_drawdown_halt:
                self._halt(
                    ts, "max_drawdown", {"drawdown": dd, "limit": self.limits.max_drawdown_halt}
                )

    # ----------------------------------------------------------------- order review
    def review_target(self, ts: pd.Timestamp, instrument: str, requested: float) -> RiskDecision:
        """Clip a requested weight to the configured limits."""
        ev: list[RiskEvent] = []
        if not math.isfinite(requested):
            self._halt(ts, "non_finite_signal", {"instrument": instrument, "weight": requested})
        w = requested
        if w < 0:
            ev.append(RiskEvent(str(ts), "adjusted", "no_short", f"{requested:.4f} -> 0"))
            w = 0.0
        cap = min(
            self.limits.max_position_weight,
            self.limits.max_gross_exposure,
            1.0 - self.limits.min_cash_weight,
        )
        if w > cap + 1e-12:
            ev.append(RiskEvent(str(ts), "adjusted", "position_limit", f"{w:.4f} -> {cap:.4f}"))
            w = cap
        self.events.extend(ev)
        return RiskDecision(requested, w, tuple(ev))

    def scale_to_gross(
        self,
        ts: pd.Timestamp,
        approved: dict[str, float],
        *,
        fixed: dict[str, float],
        cap: float,
    ) -> dict[str, float]:
        """Scale new targets down so that total exposure (new + unchanged book) <= cap."""
        fixed_total = sum(max(0.0, w) for w in fixed.values() if math.isfinite(w))
        new_total = sum(approved.values())
        room = max(0.0, cap - fixed_total)
        if new_total <= room + 1e-12:
            return approved
        factor = room / new_total if new_total > 0 else 0.0
        self.events.append(
            RiskEvent(str(ts), "adjusted", "gross_exposure", f"scaled new targets by {factor:.4f}")
        )
        return {i: w * factor for i, w in approved.items()}

    def allow_order(self, ts: pd.Timestamp, instrument: str) -> bool:
        """Duplicate-order protection: at most ``max_daily_orders`` per instrument per bar."""
        key = (str(pd.Timestamp(ts).date()), instrument)
        n = self._orders_today.get(key, 0)
        if n >= self.limits.max_daily_orders:
            self.events.append(RiskEvent(str(ts), "rejected", "duplicate_order", instrument))
            return False
        self._orders_today[key] = n + 1
        return True

    def cap_buy_quantity(
        self,
        ts: pd.Timestamp,
        quantity: float,
        price: float,
        commission_rate: float,
        min_commission: float,
        cash: float,
        fractional: bool,
    ) -> float:
        """Largest buy quantity <= ``quantity`` that cash can fund (incl. commission)."""
        if quantity <= 0:
            return 0.0
        cost = quantity * price
        commission = max(min_commission, cost * commission_rate)
        if cost + commission <= cash:
            return quantity
        affordable = max(0.0, (cash - min_commission) / (price * (1 + commission_rate)))
        affordable = affordable if fractional else math.floor(affordable)
        # Re-check min commission after flooring
        while (
            affordable > 0
            and affordable * price + max(min_commission, affordable * price * commission_rate)
            > cash
        ):
            affordable = affordable - 1 if not fractional else affordable * 0.999
        self.events.append(
            RiskEvent(str(ts), "adjusted", "cash_constraint", f"{quantity:.4f} -> {affordable:.4f}")
        )
        return max(0.0, affordable)

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            [e.__dict__ for e in self.events], columns=["timestamp", "kind", "rule", "detail"]
        )
