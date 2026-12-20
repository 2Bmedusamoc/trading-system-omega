from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv


@pytest.fixture(scope="session")
def synth() -> pd.DataFrame:
    return generate_synthetic_ohlcv(SyntheticSpec(n_days=800, seed=7))


def make_ohlcv(close: list[float] | np.ndarray, *, opens=None, volume=1e6, start="2020-01-01"):
    close = np.asarray(close, dtype=float)
    opens = np.asarray(opens, dtype=float) if opens is not None else close.copy()
    idx = pd.bdate_range(start, periods=len(close), name="timestamp")
    hi = np.maximum(opens, close) * 1.001
    lo = np.minimum(opens, close) * 0.999
    vol = np.full(len(close), float(volume)) if np.isscalar(volume) else np.asarray(volume, float)
    return pd.DataFrame(
        {"open": opens, "high": hi, "low": lo, "close": close, "volume": vol}, index=idx
    )


@pytest.fixture
def ohlcv_factory():
    return make_ohlcv
