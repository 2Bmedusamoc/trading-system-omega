import numpy as np
import pandas as pd
import pytest

from trading_system.backtesting import run_backtest
from trading_system.config import BacktestConfig
from trading_system.data import DatasetStore
from trading_system.data.providers.base import DownloadResult, to_canonical
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv


def test_to_canonical_tz_and_case():
    idx = pd.date_range("2024-01-02 09:30", periods=3, freq="D", tz="America/New_York")
    raw = pd.DataFrame(
        {
            "Open": [1, 2, 3],
            "High": [2, 3, 4],
            "Low": [0.5, 1, 2],
            "Close": [1.5, 2.5, 3.5],
            "Volume": [10, 20, 30],
        },
        index=idx,
    )
    df = to_canonical(raw)
    assert df.index.tz is None and (df.index == df.index.normalize()).all()
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]


def test_save_download_versions(tmp_path):
    store = DatasetStore(tmp_path)
    df = generate_synthetic_ohlcv(SyntheticSpec(n_days=60))
    r1 = DownloadResult("XYZ", df, "fake", "split_dividend", "test")
    m1 = store.save_download(r1)
    assert store.save_download(r1).dataset_id == m1.dataset_id  # same data → reused
    df2 = df.copy()
    df2.iloc[-1, 3] *= 1.01
    m2 = store.save_download(DownloadResult("XYZ", df2, "fake", "split_dividend", "test"))
    assert m2.dataset_id != m1.dataset_id and m2.dataset_id.startswith("XYZ__v")
    assert store.exists(m1.dataset_id)  # earlier version preserved
    assert store.latest_for("XYZ").dataset_id == m2.dataset_id


def test_cash_interest(ohlcv_factory):
    df = ohlcv_factory(np.full(253, 100.0))
    res = run_backtest(
        df, BacktestConfig(strategy_id="cash", cash_rate_annual=0.05, initial_capital=1000)
    )
    assert res.equity_curve.iloc[-1] == pytest.approx(1000 * 1.05, rel=1e-9)
    assert res.provenance["total_cash_interest"] == pytest.approx(50, rel=1e-6)
