"""Strategy engine: common interface, registry and reference strategies.

Importing this package registers all built-in strategies.
"""

from trading_system.strategies import benchmarks, mean_reversion, momentum  # noqa: F401  (registration)
from trading_system.strategies.base import (
    STRATEGY_REGISTRY,
    Strategy,
    StrategySpec,
    create_strategy,
    list_strategies,
    register_strategy,
)

__all__ = [
    "STRATEGY_REGISTRY",
    "Strategy",
    "StrategySpec",
    "create_strategy",
    "list_strategies",
    "register_strategy",
]
