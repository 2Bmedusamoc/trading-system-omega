"""Regenerate tests/regression/golden_metrics.json.

Run ONLY after an intentional, reviewed change to the engine, costs or strategies,
and record the reason in docs/CHANGELOG.md. Never regenerate to make a failing
test pass without understanding why it failed.

    uv run python scripts/update_regression_golden.py
"""

from __future__ import annotations

import json
from pathlib import Path

from trading_system.analytics import compute_metrics
from trading_system.backtesting import run_backtest
from trading_system.config import BacktestConfig
from trading_system.data.fingerprint import fingerprint_frame
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv

OUT = Path(__file__).parents[1] / "tests" / "regression" / "golden_metrics.json"
STRATEGIES = ["momentum_trend", "mean_reversion_zscore", "buy_and_hold", "simple_momentum"]
KEYS = ["total_return", "sharpe", "max_drawdown", "n_trades", "n_fills", "total_costs"]


def compute() -> dict:
    data = generate_synthetic_ohlcv(SyntheticSpec())
    out = {"dataset_fingerprint": fingerprint_frame(data), "strategies": {}}
    for sid in STRATEGIES:
        res = run_backtest(data, BacktestConfig(strategy_id=sid))
        m = compute_metrics(res.equity_curve, round_trips=res.round_trips, fills=res.fills)
        out["strategies"][sid] = {k: m.values[k] for k in KEYS}
    return out


if __name__ == "__main__":
    OUT.write_text(json.dumps(compute(), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
