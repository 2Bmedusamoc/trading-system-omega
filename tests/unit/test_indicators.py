import numpy as np
import pandas as pd
import pytest

from trading_system.indicators import core as ind


@pytest.fixture
def s():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=pd.bdate_range("2020-01-01", periods=5))


def test_returns(s):
    r = ind.simple_returns(s)
    assert np.isnan(r.iloc[0])
    assert r.iloc[1] == pytest.approx(1.0)
    assert ind.log_returns(s).iloc[1] == pytest.approx(np.log(2))
    assert ind.rolling_return(s, 2).iloc[4] == pytest.approx(5 / 3 - 1)


def test_sma_and_min_periods(s):
    m = ind.sma(s, 3)
    assert m.iloc[:2].isna().all()
    assert m.iloc[2] == pytest.approx(2.0)
    assert m.iloc[4] == pytest.approx(4.0)


def test_momentum_skip(s):
    assert ind.momentum(s, 3).iloc[4] == pytest.approx(5 / 2 - 1)
    assert ind.momentum(s, 3, skip=1).iloc[4] == pytest.approx(4 / 2 - 1)
    with pytest.raises(ValueError):
        ind.momentum(s, 3, skip=3)


def test_zscore_known_value(s):
    z = ind.zscore(s, 3)
    # window [3,4,5]: mean 4, sample std 1 -> z = 1
    assert z.iloc[4] == pytest.approx(1.0)


def test_zscore_zero_std_is_nan():
    flat = pd.Series([2.0] * 5)
    assert ind.zscore(flat, 3).isna().all()


def test_atr_true_range():
    h = pd.Series([10.0, 12.0, 11.0])
    lo = pd.Series([9.0, 10.0, 8.0])
    c = pd.Series([9.5, 11.0, 9.0])
    tr = ind.true_range(h, lo, c)
    assert list(tr) == [1.0, 2.5, 3.0]
    a = ind.atr(h, lo, c, 2)
    assert np.isnan(a.iloc[0])
    # Wilder: ewm alpha=1/2 adjust=False: 1 -> 0.5*1+0.5*2.5=1.75 -> 0.5*1.75+0.5*3=2.375
    assert a.iloc[2] == pytest.approx(2.375)


def test_volatility_annualisation():
    rng = np.random.default_rng(0)
    close = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 2000))))
    v = ind.rolling_volatility(close, 1000).iloc[-1]
    assert v == pytest.approx(0.01 * np.sqrt(252), rel=0.1)


def test_bollinger_symmetry(s):
    bb = ind.bollinger_bands(s, 3, 2)
    assert (bb["bb_upper"] - bb["bb_mid"]).iloc[4] == pytest.approx(
        (bb["bb_mid"] - bb["bb_lower"]).iloc[4]
    )


def test_invalid_window(s):
    with pytest.raises(ValueError):
        ind.sma(s, 0)


def test_relative_volume():
    v = pd.Series([100.0, 100.0, 200.0])
    assert ind.relative_volume(v, 2).iloc[2] == pytest.approx(200 / 150)
