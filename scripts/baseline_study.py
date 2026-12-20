"""Baseline robustness study of STRAT-001 and STRAT-002 on the SYNTHETIC dataset.

Exercises the validation tooling end to end (walk-forward, sensitivity, cost stress,
bootstrap). Synthetic data tests the code, not the hypotheses.

    uv run python scripts/baseline_study.py
"""

from __future__ import annotations

import pandas as pd

from trading_system.analytics import compute_metrics
from trading_system.backtesting import run_backtest
from trading_system.config import BacktestConfig, CostModel
from trading_system.config.paths import ProjectPaths
from trading_system.data import DatasetStore
from trading_system.experiments import (
    block_bootstrap_sharpe,
    parameter_sensitivity,
    walk_forward_evaluate,
    walk_forward_folds,
)

GRIDS = {
    "momentum_trend": {"fast_window": [30, 50, 70], "slow_window": [150, 200, 250]},
    "mean_reversion_zscore": {"window": [10, 20, 30], "entry_z": [-1.5, -2.0, -2.5]},
}


def md(df: pd.DataFrame, index: bool = True) -> str:
    """Minimal Markdown table (avoids an extra 'tabulate' dependency)."""
    d = df.reset_index() if index else df
    head = "| " + " | ".join(map(str, d.columns)) + " |"
    sep = "|" + "---|" * len(d.columns)
    rows = [
        "| " + " | ".join("n/a" if pd.isna(v) else str(v) for v in r) + " |"
        for r in d.itertuples(index=False)
    ]
    return "\n".join([head, sep, *rows])


def main() -> None:
    paths = ProjectPaths.default()
    store = DatasetStore(paths.data)
    if not store.exists("SYNTH_DAILY"):
        store.create_synthetic("SYNTH_DAILY")
    data = store.load("SYNTH_DAILY")
    out = paths.reports / "baseline_study"
    out.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 160)
    lines = ["# Baseline study (synthetic data — code validation only)\n"]
    for sid, grid in GRIDS.items():
        cfg = BacktestConfig(strategy_id=sid)
        folds = walk_forward_folds(data.index, 252, 252, embargo=5)
        wf = walk_forward_evaluate(data, cfg, folds)
        sens = parameter_sensitivity(data, cfg, grid)
        stress = {}
        for label, mult in (("costs x0", 0.0), ("costs x1", 1.0), ("costs x2", 2.0)):
            c = CostModel(commission_bps=5 * mult, spread_bps=5 * mult, slippage_bps=5 * mult)
            r = run_backtest(data, cfg.model_copy(update={"costs": c}))
            stress[label] = compute_metrics(r.equity_curve, round_trips=r.round_trips).values
        base = run_backtest(data, cfg)
        boot = block_bootstrap_sharpe(base.returns, n_boot=1000, seed=0)
        wf.to_csv(out / f"{sid}_walk_forward.csv", index=False)
        sens.to_csv(out / f"{sid}_sensitivity.csv", index=False)
        cols = [
            "fold",
            "test_start",
            "test_end",
            "total_return",
            "sharpe",
            "max_drawdown",
            "n_trades",
        ]
        lines += [
            f"\n## {sid}\n",
            "### Walk-forward (fixed illustrative params, 252-bar test windows)\n",
            md(wf[cols].round(4), index=False),
            "\n### Parameter sensitivity (dispersion, not selection)\n",
            md(
                sens[[*grid, "total_return", "sharpe", "max_drawdown", "n_trades"]].round(4),
                index=False,
            ),
            "\n### Cost stress\n",
            md(
                pd.DataFrame(stress)
                .loc[["total_return", "sharpe", "max_drawdown"]]
                .astype(float)
                .round(4)
            ),
            (
                f"\n### Block-bootstrap Sharpe 95% CI: point {boot['sharpe']:.3f}, "
                f"[{boot['low']:.3f}, {boot['high']:.3f}], P(Sharpe<=0)={boot['prob_sharpe_le_0']:.2f}\n"
            ),
        ]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
