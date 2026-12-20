"""Independent verification of core metrics against empyrical-reloaded (Apache-2.0)."""

import warnings

import numpy as np
import pandas as pd
import pytest

ep = pytest.importorskip("empyrical")

from trading_system.analytics import compute_metrics  # noqa: E402


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_metrics_match_empyrical(seed):
    rng = np.random.default_rng(seed)
    r = rng.standard_t(4, 800) * 0.01 + 0.0003
    idx = pd.bdate_range("2018-01-01", periods=801)
    e = pd.Series(100 * np.cumprod(np.r_[1, 1 + r]), index=idx)
    rr = e.pct_change(fill_method=None).dropna()
    m = compute_metrics(e).values
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = {
            "sharpe": ep.sharpe_ratio(rr),
            "sortino": ep.sortino_ratio(rr),
            "max_drawdown": ep.max_drawdown(rr),
            "annual_volatility": ep.annual_volatility(rr),
            "cagr": ep.annual_return(rr),
            "calmar": ep.calmar_ratio(rr),
            "total_return": ep.cum_returns_final(rr),
        }
    for k, v in ref.items():
        assert m[k] == pytest.approx(float(v), rel=1e-9, abs=1e-12), k
