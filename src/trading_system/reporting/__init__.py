"""Charts and consultable reports (HTML + Markdown)."""

from trading_system.reporting.charts import drawdown_figure, equity_figure, price_figure
from trading_system.reporting.html_report import write_html_report

__all__ = ["drawdown_figure", "equity_figure", "price_figure", "write_html_report"]
