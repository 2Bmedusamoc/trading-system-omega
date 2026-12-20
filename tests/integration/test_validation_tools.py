import pandas as pd
import pytest

from trading_system.config import BacktestConfig
from trading_system.experiments import (
    block_bootstrap_sharpe,
    chronological_split,
    parameter_sensitivity,
    walk_forward_evaluate,
    walk_forward_folds,
)


def test_chronological_split(synth):
    tr, te = chronological_split(synth.index, 0.7, embargo=5)
    assert tr.max() < te.min()
    assert len(tr) == int(len(synth) * 0.7)
    assert synth.index.get_loc(te[0]) - synth.index.get_loc(tr[-1]) == 6


@pytest.mark.parametrize("anchored", [False, True])
def test_walk_forward_folds_no_overlap(synth, anchored):
    folds = walk_forward_folds(synth.index, 250, 100, embargo=5, anchored=anchored)
    assert len(folds) >= 3
    for f in folds:
        assert f.train_end < f.test_start
    for a, b in zip(folds, folds[1:], strict=False):
        assert a.test_end < b.test_start


def test_walk_forward_evaluate(synth):
    folds = walk_forward_folds(synth.index, 250, 100)
    df = walk_forward_evaluate(synth, BacktestConfig(strategy_id="momentum_trend"), folds)
    assert len(df) == len(folds)
    assert {"fold", "total_return", "sharpe"} <= set(df.columns)


def test_parameter_sensitivity_records_invalid(synth):
    df = parameter_sensitivity(
        synth.iloc[:400],
        BacktestConfig(strategy_id="momentum_trend"),
        {"fast_window": [20, 300], "slow_window": [100]},
    )
    assert len(df) == 2
    assert df["valid"].tolist() == [True, False]


def test_block_bootstrap_reproducible():
    r = pd.Series([0.01, -0.005, 0.002, 0.003, -0.01] * 40)
    a = block_bootstrap_sharpe(r, n_boot=200, seed=1)
    b = block_bootstrap_sharpe(r, n_boot=200, seed=1)
    assert a == b and a["low"] <= a["sharpe"] <= a["high"]
    assert block_bootstrap_sharpe(r.iloc[:10])["sharpe"] is None
