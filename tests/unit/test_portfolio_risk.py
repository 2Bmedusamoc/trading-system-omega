import numpy as np
import pandas as pd
import pytest

from trading_system.config.settings import RiskLimits
from trading_system.core.errors import CircuitBreakerTripped
from trading_system.portfolio import Fill, VirtualPortfolio
from trading_system.risk import RiskEngine

TS = pd.Timestamp("2024-01-02")


def fill(side, q, px=10.0, comm=0.0):
    return Fill(TS, "X", side, q, px, px, comm, TS)


def test_portfolio_buy_sell_cash():
    pf = VirtualPortfolio(1000)
    pf.apply_fill(fill("buy", 50, 10, 1))
    assert pf.cash == pytest.approx(499) and pf.quantity("X") == 50
    pf.apply_fill(fill("sell", 50, 12, 1))
    assert pf.cash == pytest.approx(499 + 600 - 1) and pf.quantity("X") == 0
    assert pf.total_commission == 2


def test_portfolio_blocks_leverage_and_short():
    pf = VirtualPortfolio(100)
    with pytest.raises(CircuitBreakerTripped, match="cash"):
        pf.apply_fill(fill("buy", 11, 10))
    with pytest.raises(CircuitBreakerTripped, match="short"):
        pf.apply_fill(fill("sell", 1, 10))


def test_risk_clips_weights():
    r = RiskEngine(RiskLimits(max_position_weight=0.5))
    assert r.review_target(TS, "X", 0.9).approved_weight == 0.5
    assert r.review_target(TS, "X", -0.3).approved_weight == 0.0
    r2 = RiskEngine(RiskLimits(min_cash_weight=0.2))
    assert r2.review_target(TS, "X", 1.0).approved_weight == pytest.approx(0.8)


def test_risk_non_finite_signal_halts():
    with pytest.raises(CircuitBreakerTripped):
        RiskEngine(RiskLimits()).review_target(TS, "X", float("nan"))


def test_duplicate_order_guard():
    r = RiskEngine(RiskLimits(max_daily_orders=1))
    assert r.allow_order(TS, "X")
    assert not r.allow_order(TS, "X")
    assert r.allow_order(TS + pd.Timedelta(days=1), "X")


def test_drawdown_halt_and_emergency_stop():
    r = RiskEngine(RiskLimits(max_drawdown_halt=0.2))
    r.monitor(TS, equity=100, cash=100, positions={}, prices={})
    with pytest.raises(CircuitBreakerTripped, match="max_drawdown"):
        r.monitor(TS, equity=79, cash=79, positions={}, prices={})
    r2 = RiskEngine(RiskLimits())
    r2.emergency_stop("manual")
    with pytest.raises(CircuitBreakerTripped, match="emergency"):
        r2.monitor(TS, equity=1, cash=1, positions={}, prices={})


def test_inconsistent_state_halts():
    r = RiskEngine(RiskLimits())
    with pytest.raises(CircuitBreakerTripped, match="inconsistent"):
        r.monitor(TS, equity=200, cash=100, positions={"X": 1}, prices={"X": 50})
    with pytest.raises(CircuitBreakerTripped, match="non_finite"):
        r.monitor(TS, equity=np.inf, cash=1, positions={}, prices={})


def test_invalid_bar_halts():
    r = RiskEngine(RiskLimits())
    bar = pd.Series({"open": 1.0, "high": 0.5, "low": 0.9, "close": 1.0, "volume": 1.0})
    with pytest.raises(CircuitBreakerTripped, match="invalid_data"):
        r.check_bar(TS, bar)
    r2 = RiskEngine(RiskLimits(halt_on_invalid_data=False))
    assert r2.check_bar(TS, bar) is False


def test_cap_buy_quantity():
    r = RiskEngine(RiskLimits())
    q = r.cap_buy_quantity(TS, 100, 10.0, 0.001, 0.0, 500.0, fractional=False)
    assert q == 49 and q * 10 * 1.001 <= 500


def test_limits_are_frozen():
    lim = RiskLimits()
    with pytest.raises(Exception):  # noqa: B017 - pydantic frozen error
        lim.max_position_weight = 2  # type: ignore[misc]
