"""Indicator implementations (pandas, vectorised, trailing windows only).

Implemented in-house rather than via TA-Lib / pandas-ta: the formulas are short,
well-documented, and owning them lets us test causality precisely. See
docs/THIRD_PARTY_AUDIT.md for the evaluation of indicator libraries.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def _check_window(window: int) -> None:
    if not isinstance(window, int | np.integer) or window < 1:
        raise ValueError(f"window must be a positive integer, got {window!r}")


# ----------------------------------------------------------------- returns
def simple_returns(close: pd.Series) -> pd.Series:
    return close.pct_change(fill_method=None)


def log_returns(close: pd.Series) -> pd.Series:
    return np.log(close / close.shift(1))


def rolling_return(close: pd.Series, window: int) -> pd.Series:
    """Return over the trailing ``window`` bars: close_t / close_{t-window} - 1."""
    _check_window(window)
    return close / close.shift(window) - 1.0


# ----------------------------------------------------------------- trend / momentum
def sma(series: pd.Series, window: int) -> pd.Series:
    _check_window(window)
    return series.rolling(window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    _check_window(span)
    return series.ewm(span=span, adjust=False, min_periods=span).mean()


def momentum(close: pd.Series, window: int, skip: int = 0) -> pd.Series:
    """Time-series momentum: return from t-window to t-skip (skip excludes recent bars)."""
    _check_window(window)
    if skip < 0 or skip >= window:
        raise ValueError("skip must satisfy 0 <= skip < window")
    return close.shift(skip) / close.shift(window) - 1.0


def rate_of_change(close: pd.Series, window: int) -> pd.Series:
    return rolling_return(close, window) * 100.0


# ----------------------------------------------------------------- volatility
def rolling_volatility(close: pd.Series, window: int, annualize: bool = True) -> pd.Series:
    """Rolling std of log returns (sample std, ddof=1)."""
    _check_window(window)
    vol = log_returns(close).rolling(window, min_periods=window).std(ddof=1)
    return vol * np.sqrt(TRADING_DAYS) if annualize else vol


def realized_volatility(close: pd.Series, window: int, annualize: bool = True) -> pd.Series:
    """Root of mean squared log returns (zero-mean estimator)."""
    _check_window(window)
    rv = np.sqrt((log_returns(close) ** 2).rolling(window, min_periods=window).mean())
    return rv * np.sqrt(TRADING_DAYS) if annualize else rv


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    prev = close.shift(1)
    tr = pd.concat([high - low, (high - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    tr.iloc[:1] = (high - low).iloc[:1]
    return tr


def atr(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """Average True Range with Wilder smoothing (alpha = 1/window)."""
    _check_window(window)
    tr = true_range(high, low, close)
    return tr.ewm(alpha=1.0 / window, adjust=False, min_periods=window).mean()


def volatility_ratio(close: pd.Series, short: int, long: int) -> pd.Series:
    if short >= long:
        raise ValueError("short window must be < long window")
    return rolling_volatility(close, short, False) / rolling_volatility(close, long, False)


# ----------------------------------------------------------------- statistics
def rolling_mean(series: pd.Series, window: int) -> pd.Series:
    return sma(series, window)


def rolling_std(series: pd.Series, window: int) -> pd.Series:
    _check_window(window)
    return series.rolling(window, min_periods=window).std(ddof=1)


def zscore(series: pd.Series, window: int) -> pd.Series:
    """(x_t - mean_{t-window+1..t}) / std_{t-window+1..t}. NaN when std == 0."""
    mu = rolling_mean(series, window)
    sd = rolling_std(series, window)
    return (series - mu) / sd.where(sd > 0)


def bollinger_bands(close: pd.Series, window: int = 20, n_std: float = 2.0) -> pd.DataFrame:
    mid = sma(close, window)
    sd = close.rolling(window, min_periods=window).std(ddof=0)
    return pd.DataFrame({"bb_mid": mid, "bb_upper": mid + n_std * sd, "bb_lower": mid - n_std * sd})


def rolling_skew(series: pd.Series, window: int) -> pd.Series:
    _check_window(window)
    return series.rolling(window, min_periods=window).skew()


def rolling_kurtosis(series: pd.Series, window: int) -> pd.Series:
    """Excess kurtosis (Fisher)."""
    _check_window(window)
    return series.rolling(window, min_periods=window).kurt()


def rolling_correlation(a: pd.Series, b: pd.Series, window: int) -> pd.Series:
    _check_window(window)
    return a.rolling(window, min_periods=window).corr(b)


# ----------------------------------------------------------------- volume
def relative_volume(volume: pd.Series, window: int = 20) -> pd.Series:
    avg = sma(volume, window)
    return volume / avg.where(avg > 0)


def volume_change(volume: pd.Series) -> pd.Series:
    prev = volume.shift(1)
    return volume / prev.where(prev > 0) - 1.0
