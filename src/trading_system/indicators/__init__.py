"""Causal technical and statistical indicators.

Every function here is *trailing*: the value at time t depends only on inputs at
times <= t. This is enforced by tests/unit/test_no_lookahead.py, which recomputes
each indicator on truncated history and compares.
"""

from trading_system.indicators.core import (
    atr,
    bollinger_bands,
    ema,
    log_returns,
    momentum,
    rate_of_change,
    realized_volatility,
    relative_volume,
    rolling_correlation,
    rolling_kurtosis,
    rolling_mean,
    rolling_return,
    rolling_skew,
    rolling_std,
    rolling_volatility,
    simple_returns,
    sma,
    true_range,
    volatility_ratio,
    volume_change,
    zscore,
)

__all__ = [
    "atr",
    "bollinger_bands",
    "ema",
    "log_returns",
    "momentum",
    "rate_of_change",
    "realized_volatility",
    "relative_volume",
    "rolling_correlation",
    "rolling_kurtosis",
    "rolling_mean",
    "rolling_return",
    "rolling_skew",
    "rolling_std",
    "rolling_volatility",
    "simple_returns",
    "sma",
    "true_range",
    "volatility_ratio",
    "volume_change",
    "zscore",
]
