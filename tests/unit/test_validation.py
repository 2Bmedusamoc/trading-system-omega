import numpy as np
import pandas as pd

from trading_system.validation import Severity, validate_ohlcv


def checks(rep, sev=None):
    return {i.check for i in rep.issues if sev is None or i.severity is sev}


def test_clean_data_passes(ohlcv_factory):
    df = ohlcv_factory(np.linspace(100, 110, 50))
    rep = validate_ohlcv(df, adjustment="none")
    assert rep.status == "passed", rep.to_frame()


def test_detects_errors(ohlcv_factory):
    df = ohlcv_factory(np.linspace(100, 110, 30))
    df.iloc[3, df.columns.get_loc("close")] = np.nan
    df.iloc[5, df.columns.get_loc("open")] = -1.0
    df.iloc[7, df.columns.get_loc("volume")] = -5
    df.iloc[9, df.columns.get_loc("high")] = df["low"].iloc[9] * 0.5
    rep = validate_ohlcv(df, adjustment="none")
    errs = checks(rep, Severity.ERROR)
    assert {"missing_values", "non_positive_price", "negative_volume", "ohlc_inconsistent"} <= errs
    assert not rep.is_valid


def test_duplicates_and_order(ohlcv_factory):
    df = ohlcv_factory(np.linspace(100, 110, 10))
    dup = pd.concat([df, df.iloc[[2]]])
    assert "duplicate_timestamps" in checks(validate_ohlcv(dup, adjustment="none"))
    rev = df.iloc[::-1]
    assert "unordered_timestamps" in checks(validate_ohlcv(rev, adjustment="none"))


def test_warnings(ohlcv_factory):
    close = np.r_[np.linspace(100, 110, 20), [110.0] * 6, np.linspace(110, 50, 2)]
    df = ohlcv_factory(close)
    df.iloc[0, df.columns.get_loc("volume")] = 0
    rep = validate_ohlcv(df, as_of=df.index[-1] + pd.Timedelta(days=40))
    w = checks(rep, Severity.WARNING)
    assert {
        "zero_volume",
        "stale_prices",
        "extreme_returns",
        "stale_dataset",
        "adjustment_unknown",
    } <= w
    assert rep.is_valid  # warnings do not block


def test_gaps_weekend_and_intraday(ohlcv_factory):
    df = ohlcv_factory(np.linspace(100, 110, 10))
    idx = list(df.index)
    idx[5] = idx[5] + pd.Timedelta(days=20)
    idx[6:] = [d + pd.Timedelta(days=20) for d in idx[6:]]
    df.index = pd.DatetimeIndex(idx, name="timestamp")
    assert "calendar_gaps" in checks(validate_ohlcv(df, adjustment="none"))
    df2 = ohlcv_factory(np.linspace(100, 110, 10))
    df2.index = df2.index + pd.Timedelta(hours=10)
    assert "frequency" in checks(validate_ohlcv(df2, adjustment="none"))
    df3 = ohlcv_factory(np.linspace(100, 110, 10))
    df3.index = pd.date_range("2024-01-06", periods=10, freq="D", name="timestamp")  # Saturday
    assert "weekend_bars" in checks(validate_ohlcv(df3, adjustment="none"))


def test_empty_and_missing_columns():
    assert not validate_ohlcv(pd.DataFrame()).is_valid
    df = pd.DataFrame({"close": [1.0]}, index=pd.DatetimeIndex(["2020-01-01"]))
    assert "schema" in checks(validate_ohlcv(df))


def test_validation_does_not_modify(ohlcv_factory):
    df = ohlcv_factory(np.linspace(100, 110, 10))
    before = df.copy()
    validate_ohlcv(df)
    pd.testing.assert_frame_equal(df, before)
