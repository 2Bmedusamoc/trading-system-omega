"""Common strategy interface (weight-centric).

A strategy maps a causal view of market data to a *target portfolio weight*
in [0, 1] for each bar, decided at the bar's close. The weight is a request:
the independent risk engine may reduce it and the backtester decides when and
at what simulated price it is executed. Strategies never see the portfolio,
never place orders and cannot alter risk limits.

Inspired by the weight-centric contract of FinRL-X and LEAN's separation of
Alpha / Portfolio Construction / Risk / Execution (see docs/RESEARCH_SOURCES.md).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, ClassVar, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict

from trading_system.core.errors import StrategyError


class StrategySpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    strategy_id: str
    name: str
    family: str
    description: str
    hypothesis: str
    required_columns: tuple[str, ...] = ("close",)
    frequency: str = "1D"
    signal_rule: str
    exit_rule: str
    limitations: tuple[str, ...] = ()
    status: Literal["experimental", "benchmark", "validated", "rejected"] = "experimental"
    is_benchmark: bool = False


class StrategyParams(BaseModel):
    """Base class for strategy parameters (validated, immutable)."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Strategy(ABC):
    spec: ClassVar[StrategySpec]
    Params: ClassVar[type[StrategyParams]] = StrategyParams

    def __init__(self, **params: Any) -> None:
        self.params = self.Params(**params)

    @property
    def warmup(self) -> int:
        """Number of bars before the first meaningful signal."""
        return 0

    @abstractmethod
    def _compute(self, data: pd.DataFrame) -> pd.Series:
        """Return raw target weights indexed like ``data``. Must be causal."""

    def target_weights(self, data: pd.DataFrame) -> pd.Series:
        """Validated target weights in [0, 1]; NaN (warm-up) becomes 0 (flat)."""
        missing = [c for c in self.spec.required_columns if c not in data.columns]
        if missing:
            raise StrategyError(f"{self.spec.strategy_id}: missing columns {missing}")
        w = self._compute(data)
        if not isinstance(w, pd.Series) or not w.index.equals(data.index):
            raise StrategyError(f"{self.spec.strategy_id}: output must be a Series on data.index")
        w = w.astype(float).fillna(0.0)
        vals = w.to_numpy()
        if not np.isfinite(vals).all():
            raise StrategyError(f"{self.spec.strategy_id}: non-finite target weights")
        if (vals < -1e-12).any() or (vals > 1 + 1e-12).any():
            raise StrategyError(
                f"{self.spec.strategy_id}: weights must be within [0, 1] (long-only, no leverage)"
            )
        w = w.clip(0.0, 1.0)
        w.name = "target_weight"
        return w

    def describe(self) -> dict[str, Any]:
        return {**self.spec.model_dump(), "params": self.params.model_dump()}


STRATEGY_REGISTRY: dict[str, type[Strategy]] = {}


def register_strategy(cls: type[Strategy]) -> type[Strategy]:
    sid = cls.spec.strategy_id
    if sid in STRATEGY_REGISTRY and STRATEGY_REGISTRY[sid] is not cls:
        raise StrategyError(f"Duplicate strategy id '{sid}'")
    STRATEGY_REGISTRY[sid] = cls
    return cls


def create_strategy(strategy_id: str, **params: Any) -> Strategy:
    if strategy_id not in STRATEGY_REGISTRY:
        raise StrategyError(
            f"Unknown strategy '{strategy_id}'. Available: {sorted(STRATEGY_REGISTRY)}"
        )
    return STRATEGY_REGISTRY[strategy_id](**params)


def list_strategies(include_benchmarks: bool = True) -> list[type[Strategy]]:
    return [c for c in STRATEGY_REGISTRY.values() if include_benchmarks or not c.spec.is_benchmark]


WeightFn = Callable[[pd.DataFrame], pd.Series]
