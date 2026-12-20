"""Provider interface and registry."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pandas as pd

from trading_system.core.errors import OmegaError
from trading_system.core.schema import OHLCV_COLUMNS


@dataclass
class DownloadResult:
    ticker: str
    data: pd.DataFrame  # canonical OHLCV, tz-naive daily index
    source: str
    adjustment: str
    data_license: str
    currency: str = "unknown"
    timezone: str = "exchange-local"
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    notes: list[str] = field(default_factory=list)


Fetcher = Callable[[str, str | None, str | None], DownloadResult]
PROVIDERS: dict[str, Callable[[], Fetcher]] = {}


def register(name: str):
    def deco(factory: Callable[[], Fetcher]) -> Callable[[], Fetcher]:
        PROVIDERS[name] = factory
        return factory

    return deco


def get_provider(name: str) -> Fetcher:
    # Import modules lazily so optional dependencies are only needed when used.
    from trading_system.data.providers import csv_folder, yahoo  # noqa: F401

    if name not in PROVIDERS:
        raise OmegaError(f"Unknown provider '{name}'. Available: {sorted(PROVIDERS)}")
    return PROVIDERS[name]()


def to_canonical(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise a provider frame: lower-case columns, tz-naive session dates, float64."""
    out = df.rename(columns=str.lower)
    missing = [c for c in OHLCV_COLUMNS if c not in out.columns]
    if missing:
        raise OmegaError(f"Provider data missing columns {missing}")
    idx = pd.DatetimeIndex(out.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    out = out[list(OHLCV_COLUMNS)].astype("float64")
    out.index = idx.normalize().rename("timestamp")
    return out.sort_index()
