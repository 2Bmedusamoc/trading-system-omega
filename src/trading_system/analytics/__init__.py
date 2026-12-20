"""Performance analytics with explicit small-sample guards."""

from trading_system.analytics.metrics import (
    MetricReport,
    compute_metrics,
    drawdown_series,
    metrics_table,
)

__all__ = ["MetricReport", "compute_metrics", "drawdown_series", "metrics_table"]
