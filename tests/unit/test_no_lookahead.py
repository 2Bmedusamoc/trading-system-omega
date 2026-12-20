"""Temporal non-leakage tests.

For every feature and every registered strategy, the value at time t computed
on the full history must equal the value computed on history truncated at t,
and must not change when FUTURE data is perturbed.
"""

import numpy as np
import pandas as pd
import pytest

from trading_system.features import FEATURES, forward_returns
from trading_system.strategies import STRATEGY_REGISTRY, create_strategy

CUTS = [260, 400, 555, 799]


def _perturb_future(df: pd.DataFrame, t: int, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = df.copy()
    n = len(df) - t - 1
    if n > 0:
        factor = np.exp(rng.normal(0, 0.2, n))
        for c in ("open", "high", "low", "close"):
            out.iloc[t + 1 :, out.columns.get_loc(c)] *= factor
        out.iloc[t + 1 :, out.columns.get_loc("volume")] *= 3
    return out


@pytest.mark.parametrize("name", sorted(FEATURES))
def test_feature_is_causal(synth, name):
    fn = FEATURES[name][1]
    full = fn(synth)
    for t in CUTS:
        trunc = fn(synth.iloc[: t + 1])
        pd.testing.assert_series_equal(
            full.iloc[: t + 1], trunc, check_names=False, rtol=1e-9, atol=1e-12
        )
        pert = fn(_perturb_future(synth, t))
        pd.testing.assert_series_equal(
            full.iloc[: t + 1], pert.iloc[: t + 1], check_names=False, rtol=1e-9, atol=1e-12
        )


@pytest.mark.parametrize("sid", sorted(STRATEGY_REGISTRY))
def test_strategy_is_causal(synth, sid):
    strat = create_strategy(sid)
    full = strat.target_weights(synth)
    for t in CUTS:
        trunc = strat.target_weights(synth.iloc[: t + 1])
        pd.testing.assert_series_equal(full.iloc[: t + 1], trunc)
        pert = strat.target_weights(_perturb_future(synth, t))
        pd.testing.assert_series_equal(full.iloc[: t + 1], pert.iloc[: t + 1])


def test_forward_returns_flagged_and_lookahead(synth):
    fr = forward_returns(synth["close"], 5)
    assert fr.attrs.get("lookahead") is True
    assert fr.iloc[-5:].isna().all()  # needs future data → undefined at the end
