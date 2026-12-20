import numpy as np
import pandas as pd
import pytest

from trading_system.backtesting import run_backtest, run_with_benchmarks
from trading_system.config import BacktestConfig, CostModel, ExecutionModel, RiskLimits
from trading_system.core.errors import DataValidationError
from trading_system.strategies import Strategy, StrategySpec, register_strategy

NO_COST = CostModel(commission_bps=0, spread_bps=0, slippage_bps=0)
NO_CAP = ExecutionModel(max_participation_of_volume=None)


def cfg(sid="buy_and_hold", **kw):
    base = {"strategy_id": sid, "costs": NO_COST, "execution": NO_CAP, "initial_capital": 10_000}
    base.update(kw)
    return BacktestConfig(**base)


def test_signal_at_close_fill_at_next_open(ohlcv_factory):
    df = ohlcv_factory([100, 101, 102, 103], opens=[99, 105, 101, 104])
    res = run_backtest(df, cfg())
    f = res.fills.iloc[0]
    assert f["decision_timestamp"] == df.index[0]
    assert f["timestamp"] == df.index[1]
    assert f["reference_price"] == 105  # next OPEN, not the decision close
    # target = floor(1.0 * 10000 / close_0=100) = 100 shares; cash caps it at the 105 open
    assert f["quantity"] == 95


def test_quantity_respects_cash_and_whole_shares(ohlcv_factory):
    df = ohlcv_factory([100, 101, 102, 103], opens=[99, 105, 101, 104])
    res = run_backtest(df, cfg())
    f = res.fills.iloc[0]
    assert f["quantity"] == int(f["quantity"])
    assert f["quantity"] * f["fill_price"] <= 10_000
    assert (res.equity["cash"] >= 0).all()


def test_cost_model_applied_exactly(ohlcv_factory):
    df = ohlcv_factory([100, 100, 100, 100], opens=[100, 100, 100, 100])
    costs = CostModel(commission_bps=10, spread_bps=20, slippage_bps=5)
    res = run_backtest(df, cfg(costs=costs, risk=RiskLimits(max_position_weight=0.5)))
    f = res.fills.iloc[0]
    assert f["fill_price"] == pytest.approx(100 * (1 + (10 + 5) / 1e4))
    assert f["commission"] == pytest.approx(f["quantity"] * f["fill_price"] * 10 / 1e4)
    # Equity after the fill reflects costs: lower than initial capital at unchanged prices
    assert res.equity["equity"].iloc[-1] < 10_000


def test_equity_accounting_identity(synth):
    res = run_backtest(synth, cfg("mean_reversion_zscore", costs=CostModel()))
    e = res.equity
    assert np.allclose(e["equity"], e["cash"] + e["position_value"])
    assert (e["position_qty"] >= 0).all() and (e["cash"] >= -1e-6).all()
    assert (e["weight"] <= 1 + 1e-9).all()


def test_no_fill_from_last_bar_decision(ohlcv_factory):
    @register_strategy
    class LastBarOnly(Strategy):
        spec = StrategySpec(
            strategy_id="_test_last_bar",
            name="t",
            family="test",
            description="d",
            hypothesis="h",
            signal_rule="s",
            exit_rule="e",
        )

        def _compute(self, data):
            w = pd.Series(0.0, index=data.index)
            w.iloc[-1] = 1.0
            return w

    df = ohlcv_factory([100, 101, 102])
    res = run_backtest(df, cfg("_test_last_bar"))
    assert res.fills.empty


def test_cash_benchmark_is_flat(synth):
    res = run_backtest(synth, cfg("cash"))
    assert (res.equity["equity"] == 10_000).all() and res.fills.empty


def test_reproducible(synth):
    c = cfg("momentum_trend", costs=CostModel())
    a, b = run_backtest(synth, c), run_backtest(synth, c)
    pd.testing.assert_frame_equal(a.equity, b.equity)
    pd.testing.assert_frame_equal(a.fills, b.fills)


def test_date_range_uses_prior_history_for_warmup(synth):
    start = synth.index[400].date()
    res = run_backtest(synth, cfg("momentum_trend", start=start))
    assert res.equity.index[0] == synth.index[400]
    full = run_backtest(synth, cfg("momentum_trend"))
    # Same weights on overlapping dates (warm-up came from history before start)
    assert res.equity["target_weight"].equals(full.equity["target_weight"].loc[res.equity.index])


def test_drawdown_circuit_breaker(synth):
    res = run_backtest(synth, cfg(risk=RiskLimits(max_drawdown_halt=0.05)))
    assert res.halted
    assert res.halt_diagnostic["rule"] == "max_drawdown"
    assert len(res.equity) < len(synth)


def test_liquidity_cap(ohlcv_factory):
    df = ohlcv_factory([100.0] * 5, volume=100)
    res = run_backtest(df, cfg(execution=ExecutionModel(max_participation_of_volume=0.1)))
    assert res.fills["quantity"].max() <= 10
    assert any("liquidity" in w for w in res.warnings)


def test_invalid_data_rejected(ohlcv_factory):
    df = ohlcv_factory([100.0, 101.0, 102.0])
    df.iloc[1, df.columns.get_loc("close")] = np.nan
    with pytest.raises(DataValidationError):
        run_backtest(df, cfg())


def test_benchmarks_share_dates_and_costs(synth):
    c = cfg("momentum_trend", costs=CostModel(), benchmarks=("cash", "buy_and_hold"))
    out = run_with_benchmarks(synth, c)
    assert set(out) == {"momentum_trend", "cash", "buy_and_hold"}
    idx = out["momentum_trend"].equity.index
    for r in out.values():
        assert r.equity.index.equals(idx)
        assert r.config.costs == c.costs


def test_round_trips_net_pnl_matches_equity(synth):
    res = run_backtest(synth, cfg("mean_reversion_zscore", costs=CostModel()))
    e = res.equity
    if e["position_qty"].iloc[-1] == 0:
        assert res.round_trips["pnl"].sum() == pytest.approx(
            e["equity"].iloc[-1] - 10_000, rel=1e-6
        )
