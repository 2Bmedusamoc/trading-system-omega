"""Walk-forward "training": parameters are chosen on past data only, then tested
out-of-sample on the following window. The stitched out-of-sample (OOS) equity is
the only honest performance estimate produced by this module.

Selection is a plain grid search on the training window (objective: Sharpe by
default). Every evaluated combination is counted as a trial so that the multiple-
testing burden is visible (see analytics.significance).
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from trading_system.analytics.metrics import compute_metrics
from trading_system.backtesting.engine import run_portfolio_backtest
from trading_system.config.settings import BacktestConfig
from trading_system.experiments.validation import WalkForwardFold

OBJECTIVES = ("sharpe", "sortino", "calmar", "total_return")


@dataclass
class TrainingResult:
    strategy_id: str
    folds: pd.DataFrame  # one row per fold: chosen params, train score, test metrics
    trials: pd.DataFrame  # every (fold, params) evaluated on training windows
    oos_returns: pd.Series  # stitched out-of-sample daily returns
    n_trials: int
    param_stability: dict[str, Any] = field(default_factory=dict)

    @property
    def oos_equity(self) -> pd.Series:
        return (1 + self.oos_returns).cumprod()


def _grid(grid: dict[str, list[Any]]) -> list[dict[str, Any]]:
    keys = list(grid)
    return [dict(zip(keys, combo, strict=True)) for combo in itertools.product(*grid.values())]


def _window(datasets: dict[str, pd.DataFrame], end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """History up to ``end`` (inclusive) — the strategy never sees later bars."""
    out = {k: v[v.index <= end] for k, v in datasets.items()}
    return {k: v for k, v in out.items() if len(v) > 1}


def _score(res, objective: str) -> float:
    m = compute_metrics(res.equity_curve, round_trips=res.round_trips, fills=res.fills).values
    v = m.get(objective)
    return float(v) if v is not None and math.isfinite(v) else -math.inf


def _halt_text(diag: dict[str, Any] | None) -> str:
    diag = diag or {}
    return f"{diag.get('reason', diag.get('rule', 'unknown'))} at {diag.get('timestamp', '?')}"


def walk_forward_train(
    datasets: dict[str, pd.DataFrame],
    base: BacktestConfig,
    grid: dict[str, list[Any]],
    folds: list[WalkForwardFold],
    *,
    objective: str = "sharpe",
    allocations: dict[str, float] | None = None,
) -> TrainingResult:
    if objective not in OBJECTIVES:
        raise ValueError(f"objective must be one of {OBJECTIVES}")
    combos = _grid(grid) or [{}]
    fold_rows, trial_rows, oos = [], [], []
    for f in folds:
        hist_train = _window(datasets, f.train_end)
        best, best_score = None, -math.inf
        for params in combos:
            p = {**base.strategy_params, **params}
            try:
                cfg = base.model_copy(
                    update={
                        "strategy_params": p,
                        "start": f.train_start.date(),
                        "end": f.train_end.date(),
                    }
                )
                res = run_portfolio_backtest(hist_train, cfg, allocations=allocations)
                if res.halted:
                    score, err = -math.inf, "halted: " + _halt_text(res.halt_diagnostic)
                else:
                    score, err = _score(res, objective), ""
            except Exception as exc:  # noqa: BLE001 - invalid combos are recorded, not hidden
                score, err = -math.inf, str(exc)
            trial_rows.append({"fold": f.fold, **params, "train_score": score, "error": err})
            if score > best_score:
                best, best_score = params, score
        if best is None:
            fold_rows.append(
                {
                    "fold": f.fold,
                    "test_start": f.test_start.date(),
                    "test_end": f.test_end.date(),
                    "status": "no valid params",
                }
            )
            continue
        hist_test = _window(datasets, f.test_end)
        cfg = base.model_copy(
            update={
                "strategy_params": {**base.strategy_params, **best},
                "start": f.test_start.date(),
                "end": f.test_end.date(),
            }
        )
        res = run_portfolio_backtest(hist_test, cfg, allocations=allocations)
        m = compute_metrics(
            res.equity_curve,
            round_trips=res.round_trips,
            fills=res.fills,
            weights=res.equity["weight"],
        ).values
        oos.append(res.returns)
        fold_rows.append(
            {
                "fold": f.fold,
                "train_start": f.train_start.date(),
                "train_end": f.train_end.date(),
                "test_start": f.test_start.date(),
                "test_end": f.test_end.date(),
                "status": "halted" if res.halted else "ok",
                "halt_reason": _halt_text(res.halt_diagnostic) if res.halted else "",
                "train_score": best_score,
                **{f"param_{k}": v for k, v in best.items()},
                **{
                    f"test_{k}": m.get(k)
                    for k in (
                        "total_return",
                        "sharpe",
                        "max_drawdown",
                        "n_trades",
                        "time_in_market",
                    )
                },
            }
        )
    folds_df = pd.DataFrame(fold_rows)
    oos_r = pd.concat(oos).sort_index() if oos else pd.Series(dtype=float)
    oos_r = oos_r[~oos_r.index.duplicated(keep="first")]
    stability = {}
    for k in grid:
        col = f"param_{k}"
        if col in folds_df:
            vals = folds_df[col].dropna()
            stability[k] = {
                "values": vals.tolist(),
                "n_distinct": int(vals.nunique()),
                "most_common": vals.mode().iloc[0] if len(vals) else None,
            }
    return TrainingResult(
        base.strategy_id,
        folds_df,
        pd.DataFrame(trial_rows),
        oos_r,
        n_trials=len(trial_rows),
        param_stability=stability,
    )


def select_final_params(
    datasets: dict[str, pd.DataFrame],
    base: BacktestConfig,
    grid: dict[str, list[Any]],
    *,
    objective: str = "sharpe",
    allocations: dict[str, float] | None = None,
) -> tuple[dict[str, Any], float]:
    """Best params on the WHOLE development period (used once, for the hold-out)."""
    best, best_score = {}, -math.inf
    for params in _grid(grid) or [{}]:
        try:
            cfg = base.model_copy(update={"strategy_params": {**base.strategy_params, **params}})
            res = run_portfolio_backtest(datasets, cfg, allocations=allocations)
            s = _score(res, objective)
        except Exception:  # noqa: BLE001
            s = -np.inf
        if s > best_score:
            best, best_score = params, s
    return best, best_score
