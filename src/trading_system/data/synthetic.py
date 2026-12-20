"""Seeded synthetic OHLCV generator for tests and demos.

The series alternates between regimes (trending up, trending down, choppy
mean-reverting) so that both strategy families have something to react to.
It is NOT a model of any real market. Results on synthetic data say nothing
about real-world profitability.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SyntheticSpec:
    n_days: int = 1500
    start: str = "2015-01-02"
    start_price: float = 100.0
    seed: int = 42
    annual_vol: float = 0.20
    regime_length: int = 120  # mean regime duration in trading days
    trend_drift_annual: float = 0.25
    mean_reversion_speed: float = 0.08
    base_volume: float = 1_000_000.0


def generate_synthetic_ohlcv(spec: SyntheticSpec | None = None) -> pd.DataFrame:
    spec = spec or SyntheticSpec()
    rng = np.random.default_rng(spec.seed)
    n = spec.n_days
    dates = pd.bdate_range(spec.start, periods=n, name="timestamp")
    daily_vol = spec.annual_vol / np.sqrt(252)
    drift = spec.trend_drift_annual / 252

    # Regime path: 0 = up-trend, 1 = down-trend, 2 = mean-reverting range
    regimes = np.empty(n, dtype=int)
    i = 0
    while i < n:
        length = max(20, int(rng.exponential(spec.regime_length)))
        regimes[i : i + length] = rng.choice([0, 1, 2], p=[0.4, 0.25, 0.35])
        i += length

    log_close = np.empty(n)
    log_close[0] = np.log(spec.start_price)
    anchor = log_close[0]
    for t in range(1, n):
        eps = rng.standard_normal() * daily_vol
        r = regimes[t]
        if r == 0:
            mu = drift
        elif r == 1:
            mu = -drift
        else:
            mu = -spec.mean_reversion_speed * (log_close[t - 1] - anchor)
        if regimes[t] != regimes[t - 1]:
            anchor = log_close[t - 1]
        log_close[t] = log_close[t - 1] + mu + eps

    close = np.exp(log_close)
    gap = rng.standard_normal(n) * daily_vol * 0.3
    open_ = np.empty(n)
    open_[0] = spec.start_price
    open_[1:] = close[:-1] * np.exp(gap[1:])
    wick_hi = np.abs(rng.standard_normal(n)) * daily_vol * 0.5
    wick_lo = np.abs(rng.standard_normal(n)) * daily_vol * 0.5
    high = np.maximum(open_, close) * np.exp(wick_hi)
    low = np.minimum(open_, close) * np.exp(-wick_lo)
    volume = np.round(spec.base_volume * np.exp(rng.standard_normal(n) * 0.3))

    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=dates,
    )
    df = df.round({"open": 4, "high": 4, "low": 4, "close": 4})
    # Rounding must not break OHLC coherence.
    df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
    df["low"] = df[["open", "high", "low", "close"]].min(axis=1)
    return df
