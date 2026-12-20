import math

import numpy as np
import pandas as pd
import pytest

from trading_system.analytics import compute_metrics, drawdown_series


def eq(values):
    return pd.Series(values, index=pd.bdate_range("2020-01-01", periods=len(values)), dtype=float)


def test_total_return_and_drawdown():
    e = eq([100, 120, 90, 110])
    m = compute_metrics(e)
    assert m["total_return"] == pytest.approx(0.10)
    assert m["max_drawdown"] == pytest.approx(90 / 120 - 1)
    assert drawdown_series(e).iloc[1] == 0


def test_insufficient_sample_returns_none_with_note():
    m = compute_metrics(eq([100, 101, 102]))
    assert m["sharpe"] is None and "sharpe" in m.notes
    assert m["cagr"] is None and "cagr" in m.notes


def test_sharpe_matches_formula():
    rng = np.random.default_rng(1)
    r = rng.normal(0.0005, 0.01, 500)
    e = eq(100 * np.cumprod(np.r_[1, 1 + r]))
    m = compute_metrics(e)
    expected = r.mean() / r.std(ddof=1) * math.sqrt(252)
    assert m["sharpe"] == pytest.approx(expected, rel=1e-9)
    downside = np.sqrt(np.mean(np.minimum(r, 0) ** 2))
    assert m["sortino"] == pytest.approx(r.mean() / downside * math.sqrt(252), rel=1e-9)
    years = 500 / 252
    assert m["cagr"] == pytest.approx((e.iloc[-1] / e.iloc[0]) ** (1 / years) - 1)


def test_flat_equity_sharpe_undefined():
    m = compute_metrics(eq([100.0] * 300))
    assert m["sharpe"] is None and m["total_return"] == 0 and m["max_drawdown"] == 0


def test_trade_stats():
    rt = pd.DataFrame({"pnl": [100.0, -50.0, 30.0, -20.0]})
    m = compute_metrics(eq([100] * 30), round_trips=rt)
    assert m["win_rate"] == 0.5
    assert m["profit_factor"] == pytest.approx(130 / 70)
    assert m["expectancy"] == pytest.approx(15)
    assert m["avg_loss"] == pytest.approx(-35)


def test_profit_factor_no_losses():
    m = compute_metrics(eq([100] * 30), round_trips=pd.DataFrame({"pnl": [5.0, 3.0]}))
    assert m["profit_factor"] is None and "profit_factor" in m.notes
