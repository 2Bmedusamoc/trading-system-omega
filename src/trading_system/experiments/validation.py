"""Temporal research-validation tools.

* Chronological train/test split (never random for time series).
* Walk-forward folds with optional embargo between train and test.
* Walk-forward evaluation of a FIXED configuration (out-of-sample metrics per fold).
* Parameter sensitivity: metrics over a neighbourhood of parameters, used to
  assess STABILITY, not to pick the best value.
* Moving-block bootstrap confidence interval for the Sharpe ratio.

Purged K-fold for overlapping ML labels (López de Prado, 2018) is planned for
Milestone 9 — see docs/ROADMAP.md.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from trading_system.analytics.metrics import compute_metrics
from trading_system.backtesting.engine import run_backtest
from trading_system.config.settings import BacktestConfig


@dataclass(frozen=True)
class WalkForwardFold:
    fold: int
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp


def chronological_split(
    index: pd.DatetimeIndex, train_fraction: float = 0.7, embargo: int = 0
) -> tuple[pd.DatetimeIndex, pd.DatetimeIndex]:
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be in (0, 1)")
    if not index.is_monotonic_increasing:
        raise ValueError("index must be sorted")
    cut = int(len(index) * train_fraction)
    return index[:cut], index[cut + embargo :]


def walk_forward_folds(
    index: pd.DatetimeIndex,
    train_size: int,
    test_size: int,
    *,
    step: int | None = None,
    embargo: int = 0,
    anchored: bool = False,
) -> list[WalkForwardFold]:
    """Rolling (or anchored/expanding) windows; test always strictly after train + embargo."""
    if train_size < 1 or test_size < 1:
        raise ValueError("train_size and test_size must be >= 1")
    step = step or test_size
    folds = []
    start = 0
    k = 0
    while True:
        tr_s = 0 if anchored else start
        tr_e = start + train_size - 1
        te_s = tr_e + 1 + embargo
        te_e = te_s + test_size - 1
        if te_e >= len(index):
            break
        folds.append(WalkForwardFold(k, index[tr_s], index[tr_e], index[te_s], index[te_e]))
        start += step
        k += 1
    return folds


def walk_forward_evaluate(
    data: pd.DataFrame, config: BacktestConfig, folds: list[WalkForwardFold]
) -> pd.DataFrame:
    """Out-of-sample metrics of a fixed configuration on each test window.

    The full history before each test window is available to the strategy for
    warm-up (strategies are causal), but P&L is only simulated on the test window.
    """
    rows = []
    for f in folds:
        cfg = config.model_copy(update={"start": f.test_start.date(), "end": f.test_end.date()})
        hist = data[data.index <= f.test_end]
        res = run_backtest(hist, cfg)
        m = compute_metrics(
            res.equity_curve,
            round_trips=res.round_trips,
            fills=res.fills,
            weights=res.equity["weight"],
        )
        rows.append(
            {
                "fold": f.fold,
                "test_start": f.test_start.date(),
                "test_end": f.test_end.date(),
                "halted": res.halted,
                **m.values,
            }
        )
    return pd.DataFrame(rows)


def parameter_sensitivity(
    data: pd.DataFrame, config: BacktestConfig, grid: dict[str, list[Any]]
) -> pd.DataFrame:
    """Evaluate every combination in ``grid``. Report dispersion, do not cherry-pick."""
    keys = list(grid)
    rows = []
    for combo in itertools.product(*(grid[k] for k in keys)):
        params = {**config.strategy_params, **dict(zip(keys, combo, strict=True))}
        try:
            cfg = config.model_copy(update={"strategy_params": params})
            res = run_backtest(data, cfg)
            m = compute_metrics(res.equity_curve, round_trips=res.round_trips, fills=res.fills)
            rows.append({**dict(zip(keys, combo, strict=True)), "valid": True, **m.values})
        except (ValueError, Exception) as exc:  # invalid combos are recorded, not hidden
            rows.append({**dict(zip(keys, combo, strict=True)), "valid": False, "error": str(exc)})
    return pd.DataFrame(rows)


def block_bootstrap_sharpe(
    returns: pd.Series,
    *,
    n_boot: int = 1000,
    block: int = 20,
    seed: int = 0,
    periods_per_year: int = 252,
    ci: float = 0.95,
) -> dict[str, float | None]:
    """Moving-block bootstrap CI of the annualised Sharpe ratio (seeded, reproducible)."""
    r = returns.dropna().to_numpy()
    n = len(r)
    if n < max(2 * block, 40):
        return {"sharpe": None, "low": None, "high": None, "n": n}
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(n / block)
    stats = np.empty(n_boot)
    for b in range(n_boot):
        starts = rng.integers(0, n - block + 1, size=n_blocks)
        sample = np.concatenate([r[s : s + block] for s in starts])[:n]
        sd = sample.std(ddof=1)
        stats[b] = sample.mean() / sd * math.sqrt(periods_per_year) if sd > 0 else np.nan
    sd = r.std(ddof=1)
    point = float(r.mean() / sd * math.sqrt(periods_per_year)) if sd > 0 else None
    alpha = (1 - ci) / 2
    return {
        "sharpe": point,
        "low": float(np.nanquantile(stats, alpha)),
        "high": float(np.nanquantile(stats, 1 - alpha)),
        "prob_sharpe_le_0": float(np.nanmean(stats <= 0)),
        "n": n,
    }


def purged_kfold_splits(
    n_obs: int, n_splits: int = 5, *, label_horizon: int = 1, embargo: int = 0
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Purged K-fold with embargo for labels spanning ``label_horizon`` bars.

    Observation i uses information over bars [i, i + label_horizon - 1]. For each
    contiguous test fold, training observations whose label window overlaps the test
    window are PURGED, and the ``embargo`` bars following the test window are dropped
    from training (López de Prado 2018, ch. 7). Returns (train_positions, test_positions).
    """
    if n_splits < 2 or n_splits > n_obs:
        raise ValueError("need 2 <= n_splits <= n_obs")
    if label_horizon < 1 or embargo < 0:
        raise ValueError("label_horizon >= 1 and embargo >= 0 required")
    pos = np.arange(n_obs)
    label_end = pos + label_horizon - 1
    out = []
    for test in np.array_split(pos, n_splits):
        t0, t1 = test[0], label_end[test[-1]]
        overlaps = (label_end >= t0) & (pos <= t1)
        embargoed = (pos > test[-1]) & (pos <= test[-1] + embargo + label_horizon - 1)
        train = pos[~overlaps & ~embargoed]
        out.append((train, test))
    return out
