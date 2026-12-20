"""Regression for the first real-data study (2026-12-20).

Yahoo split+dividend adjusted prices carry float noise such as
high=46.68211364746093 < close=46.68211364746094. The validator accepted those bars but the
risk engine compared without tolerance and halted every backtest, so walk-forward training
found "no valid params" on all folds and the buy-and-hold benchmark was silently truncated.
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from trading_system.backtesting.engine import run_portfolio_backtest
from trading_system.config import BacktestConfig, ExecutionModel, RiskLimits
from trading_system.core.schema import ohlc_coherent
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv
from trading_system.experiments.training import walk_forward_train
from trading_system.experiments.validation import walk_forward_folds
from trading_system.risk.engine import RiskEngine
from trading_system.validation.checks import validate_ohlcv


def _noisy(seed: int = 1, n_bad: int = 20) -> pd.DataFrame:
    df = generate_synthetic_ohlcv(SyntheticSpec(n_days=600, seed=seed, start_price=46.68))
    rows = df.index[50 : 50 + 10 * n_bad : 10]
    # close one ulp-ish above high, exactly like the Yahoo bars
    df.loc[rows, "close"] = df.loc[rows, "high"] * (1 + 2e-16) + 1e-14
    df.loc[rows, "open"] = df.loc[rows, ["open", "high"]].min(axis=1)
    assert (df.loc[rows, "close"] > df.loc[rows, "high"]).all()
    return df


def _cfg(sid="buy_and_hold", **kw):
    return BacktestConfig(
        strategy_id=sid, execution=ExecutionModel(max_participation_of_volume=None), **kw
    )


def test_yahoo_example_is_coherent():
    assert bool(ohlc_coherent(46.0, 46.68211364746093, 45.9, 46.68211364746094))


def test_real_violation_still_detected():
    assert not bool(ohlc_coherent(46.0, 46.5, 45.9, 46.6))  # close 0.2% above high
    assert not bool(ohlc_coherent(46.0, 46.7, 46.1, 46.05))  # close below low


def test_validator_engine_and_risk_agree_on_noise():
    df = _noisy()
    assert validate_ohlcv(df, adjustment="split_dividend").is_valid
    risk = RiskEngine(RiskLimits(halt_on_invalid_data=True))
    for ts, bar in df.iterrows():
        assert risk.check_bar(ts, bar)
    res = run_portfolio_backtest({"X": df}, _cfg())
    assert not res.halted, res.halt_diagnostic
    assert len(res.returns) > 500


def test_genuinely_invalid_bar_still_halts():
    df = generate_synthetic_ohlcv(SyntheticSpec(n_days=300, seed=3))
    ts = df.index[100]
    df.loc[ts, "close"] = df.loc[ts, "high"] * 1.01
    risk = RiskEngine(RiskLimits(halt_on_invalid_data=True))
    with pytest.raises(Exception):  # noqa: B017 - CircuitBreakerTripped
        risk.check_bar(ts, df.loc[ts])


def test_training_finds_params_on_noisy_data():
    data = {"A": _noisy(1), "B": _noisy(2)}
    idx = data["A"].index
    folds = walk_forward_folds(idx, train_size=300, test_size=100, embargo=2)
    tr = walk_forward_train(data, _cfg("simple_momentum"), {"lookback": [20, 60]}, folds)
    assert (tr.folds["status"] == "ok").all()
    assert all(math.isfinite(s) for s in tr.trials["train_score"])
