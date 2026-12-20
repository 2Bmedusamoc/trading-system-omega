"""Daily event-driven historical simulator (signal at close, fill at next open)."""

from trading_system.backtesting.engine import BacktestResult, run_backtest, run_with_benchmarks

__all__ = ["BacktestResult", "run_backtest", "run_with_benchmarks"]
