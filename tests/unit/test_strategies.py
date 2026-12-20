import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from trading_system.core.errors import StrategyError
from trading_system.strategies import STRATEGY_REGISTRY, Strategy, create_strategy
from trading_system.strategies.base import StrategySpec


def test_registry_contains_reference_strategies():
    assert {
        "momentum_trend",
        "mean_reversion_zscore",
        "cash",
        "buy_and_hold",
        "simple_momentum",
    } <= set(STRATEGY_REGISTRY)


@pytest.mark.parametrize("sid", sorted(STRATEGY_REGISTRY))
def test_spec_completeness_and_bounds(synth, sid):
    s = create_strategy(sid)
    spec = s.spec
    for field in ("strategy_id", "name", "description", "hypothesis", "signal_rule", "exit_rule"):
        assert getattr(spec, field)
    w = s.target_weights(synth)
    assert w.index.equals(synth.index)
    assert ((w >= 0) & (w <= 1)).all()


def test_unknown_strategy():
    with pytest.raises(StrategyError):
        create_strategy("nope")


def test_param_validation():
    with pytest.raises(ValidationError):
        create_strategy("momentum_trend", fast_window=200, slow_window=50)
    with pytest.raises(ValidationError):
        create_strategy("mean_reversion_zscore", entry_z=-1, exit_z=-2)
    with pytest.raises(ValidationError):
        create_strategy("momentum_trend", unknown_param=1)


def test_momentum_uptrend_and_downtrend(ohlcv_factory):
    up = ohlcv_factory(np.linspace(100, 200, 300))
    w = create_strategy("momentum_trend").target_weights(up)
    assert (w.iloc[:199] == 0).all()  # warm-up: flat
    assert (w.iloc[210:] == 1).all()
    down = ohlcv_factory(np.linspace(200, 100, 300))
    assert (create_strategy("momentum_trend").target_weights(down) == 0).all()


def test_momentum_vol_target_scales(ohlcv_factory):
    rng = np.random.default_rng(0)
    close = 100 * np.exp(np.cumsum(0.002 + rng.normal(0, 0.02, 400)))
    df = ohlcv_factory(close)
    w = create_strategy("momentum_trend", vol_target=0.10).target_weights(df)
    assert w.max() < 1.0 and w.max() > 0


def test_mean_reversion_state_machine(ohlcv_factory):
    close = np.r_[
        np.full(25, 100.0) + np.tile([0.5, -0.5], 13)[:25], [90.0], [92, 95, 99, 101, 101]
    ]
    df = ohlcv_factory(close)
    w = create_strategy("mean_reversion_zscore", window=20, max_holding_bars=None).target_weights(
        df
    )
    i_drop = 25
    assert w.iloc[i_drop] == 1.0  # entered at the close of the drop
    assert w.iloc[i_drop - 1] == 0.0
    assert w.iloc[-1] == 0.0  # exited after reverting


def test_mean_reversion_time_stop(ohlcv_factory):
    close = np.r_[np.full(25, 100.0) + np.tile([0.5, -0.5], 13)[:25], np.linspace(90, 60, 30)]
    df = ohlcv_factory(close)
    w = create_strategy("mean_reversion_zscore", max_holding_bars=5).target_weights(df)
    # never holds more than 5 consecutive bars
    runs = (w > 0).astype(int).groupby((w == 0).cumsum()).sum()
    assert runs.max() <= 5


def test_invalid_strategy_output_rejected(ohlcv_factory):
    class Bad(Strategy):
        spec = StrategySpec(
            strategy_id="bad",
            name="bad",
            family="x",
            description="d",
            hypothesis="h",
            signal_rule="s",
            exit_rule="e",
        )

        def _compute(self, data):
            return pd.Series(1.5, index=data.index)

    with pytest.raises(StrategyError, match="within"):
        Bad().target_weights(ohlcv_factory([1.0, 2.0]))
