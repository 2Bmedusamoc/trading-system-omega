"""EVALUATION-ONLY labels. These use future data by construction.

Never pass the output of this module to a strategy or to a feature matrix used
for decisions. Use for supervised-learning targets with purged/embargoed splits
(see experiments.validation) and for post-hoc analysis only.
"""

from __future__ import annotations

import pandas as pd


def forward_returns(close: pd.Series, horizon: int) -> pd.Series:
    """Return from close_t to close_{t+horizon}. Uses FUTURE data."""
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    out = close.shift(-horizon) / close - 1.0
    out.name = f"fwd_ret_{horizon}d"
    out.attrs["lookahead"] = True
    return out
