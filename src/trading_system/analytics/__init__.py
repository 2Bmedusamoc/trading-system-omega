"""Performance analytics with explicit small-sample guards."""

from trading_system.analytics.metrics import (
    MetricReport,
    compute_metrics,
    drawdown_series,
    metrics_table,
)
from trading_system.analytics.significance import (
    SharpeSignificance,
    deflated_sharpe_ratio,
    expected_max_sharpe,
    probabilistic_sharpe_ratio,
)

__all__ = [
    "MetricReport",
    "SharpeSignificance",
    "compute_metrics",
    "deflated_sharpe_ratio",
    "drawdown_series",
    "expected_max_sharpe",
    "metrics_table",
    "probabilistic_sharpe_ratio",
]
