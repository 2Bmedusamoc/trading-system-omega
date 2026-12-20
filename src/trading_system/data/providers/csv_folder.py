"""Provider that reads CSV files the user exported (broker, exchange, data vendor)."""

from __future__ import annotations

from pathlib import Path

from trading_system.core.errors import OmegaError
from trading_system.data.csv_loader import load_csv
from trading_system.data.providers.base import DownloadResult, register


@register("csv_folder")
def _factory(folder: str | Path = "data/inbox"):
    root = Path(folder)

    def fetch(ticker: str, start: str | None, end: str | None) -> DownloadResult:
        path = root / f"{ticker}.csv"
        if not path.exists():
            raise OmegaError(f"Expected {path} (one CSV per ticker, named <TICKER>.csv)")
        df, _ = load_csv(path)
        if start:
            df = df[df.index >= start]
        if end:
            df = df[df.index < end]
        return DownloadResult(
            ticker=ticker,
            data=df,
            source=f"csv:{path.name}",
            adjustment="unknown",
            data_license="user-supplied",
        )

    return fetch
