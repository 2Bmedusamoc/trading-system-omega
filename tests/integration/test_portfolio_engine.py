import numpy as np
import pytest

from trading_system.backtesting.engine import run_portfolio_backtest
from trading_system.config import BacktestConfig, CostModel, ExecutionModel, RiskLimits
from trading_system.core.errors import OmegaError
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv


@pytest.fixture(scope="module")
def universe():
    return {
        f"S{k}": generate_synthetic_ohlcv(
            SyntheticSpec(n_days=500, seed=k, start_price=50 + 10 * k)
        )
        for k in range(3)
    }


def cfg(sid="buy_and_hold", **kw):
    base = {"strategy_id": sid, "execution": ExecutionModel(max_participation_of_volume=None)}
    base.update(kw)
    return BacktestConfig(**base)


def test_equal_weight_allocation(universe):
    res = run_portfolio_backtest(universe, cfg())
    w = res.weights.iloc[5:]
    assert set(res.weights.columns) == set(universe)
    assert ((w.sum(axis=1)) <= 1 + 1e-9).all()
    assert (w.iloc[0] - 1 / 3).abs().max() < 0.02  # each sleeve ~1/3 after first fill
    e = res.equity
    assert np.allclose(e["equity"], e["cash"] + e["position_value"])
    assert (e["cash"] >= -1e-6).all()


def test_concentration_limit(universe):
    res = run_portfolio_backtest(
        universe,
        cfg(risk=RiskLimits(max_position_weight=0.2)),
    )
    # Targets are capped at 0.2; realised weights may drift a little with prices.
    assert (res.weights.iloc[1:].max() < 0.2 + 0.05).all()
    assert (res.risk_events["rule"] == "position_limit").any()


def test_gross_exposure_scaling_with_cash_floor(universe):
    res = run_portfolio_backtest(universe, cfg(risk=RiskLimits(min_cash_weight=0.4)))
    gross = res.weights.iloc[2:].sum(axis=1)
    assert gross.max() <= 0.6 + 0.05
    assert gross.iloc[0] > 0.5


def test_custom_allocations_and_validation(universe):
    alloc = {"S0": 0.6, "S1": 0.2, "S2": 0.2}
    res = run_portfolio_backtest(universe, cfg(), allocations=alloc)
    assert res.weights["S0"].iloc[3] > res.weights["S1"].iloc[3] * 2
    with pytest.raises(OmegaError):
        run_portfolio_backtest(universe, cfg(), allocations={"S0": 0.8, "S1": 0.8, "S2": 0.1})
    with pytest.raises(OmegaError):
        run_portfolio_backtest(universe, cfg(), allocations={"S0": 1.0})


def test_missing_bars_no_fill_and_carry_forward(universe):
    data = dict(universe)
    gappy = data["S1"].drop(data["S1"].index[[1, 2, 3, 50, 51]])
    data["S1"] = gappy
    res = run_portfolio_backtest(data, cfg(costs=CostModel()))
    s1_fill_days = set(res.fills.loc[res.fills["instrument"] == "S1", "timestamp"])
    assert not (s1_fill_days & set(universe["S1"].index[[1, 2, 3, 50, 51]]))
    e = res.equity
    assert np.allclose(e["equity"], e["cash"] + e["position_value"])
    assert e["equity"].notna().all()


def test_rotation_never_overdraws_cash(universe):
    res = run_portfolio_backtest(universe, cfg("mean_reversion_zscore", costs=CostModel()))
    assert (res.equity["cash"] >= -1e-6).all()
    assert (res.quantities >= 0).all().all()
    if not res.round_trips.empty:
        assert "instrument" in res.round_trips.columns


def test_portfolio_provenance(universe):
    res = run_portfolio_backtest(universe, cfg())
    assert res.provenance["instruments"] == list(universe)
    assert len(res.provenance["dataset_fingerprint"]) == 64
    assert pytest.approx(sum(res.provenance["allocations"].values())) == 1.0
