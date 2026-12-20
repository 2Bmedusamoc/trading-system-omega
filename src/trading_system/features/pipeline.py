"""Feature registry.

A feature is a named function ``(ohlcv_df) -> Series`` that uses only data up to
and including the current bar. Features are *decision* inputs; anything that
looks forward lives in ``features.labels`` and must never be fed to a strategy.
"""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from trading_system.indicators import core as ind

FeatureFn = Callable[[pd.DataFrame], pd.Series]

FEATURES: dict[str, tuple[str, FeatureFn]] = {
    # price
    "ret_1d": ("price", lambda d: ind.simple_returns(d["close"])),
    "logret_1d": ("price", lambda d: ind.log_returns(d["close"])),
    "ret_5d": ("price", lambda d: ind.rolling_return(d["close"], 5)),
    "ret_20d": ("price", lambda d: ind.rolling_return(d["close"], 20)),
    "hl_range": ("price", lambda d: d["high"] / d["low"] - 1.0),
    "close_to_open": ("price", lambda d: d["close"] / d["open"] - 1.0),
    # momentum
    "mom_63d": ("momentum", lambda d: ind.momentum(d["close"], 63)),
    "mom_252d_skip21": ("momentum", lambda d: ind.momentum(d["close"], 252, 21)),
    "roc_10": ("momentum", lambda d: ind.rate_of_change(d["close"], 10)),
    "px_to_sma_50": ("momentum", lambda d: d["close"] / ind.sma(d["close"], 50) - 1.0),
    "sma_20_50_ratio": ("momentum", lambda d: ind.sma(d["close"], 20) / ind.sma(d["close"], 50)),
    # volatility
    "vol_20d": ("volatility", lambda d: ind.rolling_volatility(d["close"], 20)),
    "rvol_20d": ("volatility", lambda d: ind.realized_volatility(d["close"], 20)),
    "atr_14": ("volatility", lambda d: ind.atr(d["high"], d["low"], d["close"], 14)),
    "atr_14_pct": (
        "volatility",
        lambda d: ind.atr(d["high"], d["low"], d["close"], 14) / d["close"],
    ),
    "vol_ratio_10_60": ("volatility", lambda d: ind.volatility_ratio(d["close"], 10, 60)),
    # statistics
    "zscore_20": ("statistical", lambda d: ind.zscore(d["close"], 20)),
    "skew_60": ("statistical", lambda d: ind.rolling_skew(ind.log_returns(d["close"]), 60)),
    "kurt_60": ("statistical", lambda d: ind.rolling_kurtosis(ind.log_returns(d["close"]), 60)),
    "corr_ret_vol_20": (
        "statistical",
        lambda d: ind.rolling_correlation(
            ind.log_returns(d["close"]), ind.volume_change(d["volume"]), 20
        ),
    ),
    # volume
    "rel_volume_20": ("volume", lambda d: ind.relative_volume(d["volume"], 20)),
    "volume_chg": ("volume", lambda d: ind.volume_change(d["volume"])),
    "volume_sma_20": ("volume", lambda d: ind.sma(d["volume"], 20)),
}


def list_features() -> pd.DataFrame:
    return pd.DataFrame([{"feature": k, "family": fam} for k, (fam, _) in FEATURES.items()])


def build_features(df: pd.DataFrame, names: list[str] | None = None) -> pd.DataFrame:
    names = names or list(FEATURES)
    unknown = [n for n in names if n not in FEATURES]
    if unknown:
        raise KeyError(f"Unknown features: {unknown}")
    return pd.DataFrame({n: FEATURES[n][1](df) for n in names}, index=df.index)
