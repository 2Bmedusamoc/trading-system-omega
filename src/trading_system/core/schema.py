"""Normalised market-data schema and dataset metadata model.

Canonical in-memory layout for a single-instrument daily dataset is a
``pandas.DataFrame`` indexed by a tz-naive ``DatetimeIndex`` named ``timestamp``
(session date, in the dataset's declared timezone) with float columns
``open, high, low, close, volume``. Multi-instrument storage uses a long
layout with an extra ``instrument`` column.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

PRICE_COLUMNS: tuple[str, ...] = ("open", "high", "low", "close")
OHLCV_COLUMNS: tuple[str, ...] = (*PRICE_COLUMNS, "volume")

# Relative tolerance for OHLC coherence. Adjusted prices (e.g. Yahoo split+dividend) carry
# float rounding noise such as high=46.68211364746093 < close=46.68211364746094. Used by the
# validator, the engine and the risk engine so they can never disagree.
OHLC_REL_TOL: float = 1e-9


def ohlc_coherent(o, h, lo, c):  # noqa: ANN001, ANN201 - scalars or numpy arrays
    """True where high bounds open/close/low and low bounds open/close/high (with tolerance)."""
    import numpy as np

    o, h, lo, c = (np.asarray(x, dtype=float) for x in (o, h, lo, c))
    top = np.maximum.reduce([o, c, lo])
    bottom = np.minimum.reduce([o, c, h])
    tol_hi = OHLC_REL_TOL * np.maximum(1.0, np.abs(top))
    tol_lo = OHLC_REL_TOL * np.maximum(1.0, np.abs(bottom))
    with np.errstate(invalid="ignore"):
        return (h + tol_hi >= top) & (lo - tol_lo <= bottom)


LONG_COLUMNS: tuple[str, ...] = ("timestamp", "instrument", *OHLCV_COLUMNS)

Frequency = Literal["1D"]
Adjustment = Literal["none", "split", "split_dividend", "unknown", "synthetic"]


class TransformationRecord(BaseModel):
    """One documented change applied to a dataset (never silent)."""

    step: str
    description: str
    rows_affected: int = 0
    at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DatasetMetadata(BaseModel):
    """Provenance record kept next to every stored dataset."""

    dataset_id: str
    instrument: str
    source: str
    source_path: str | None = None
    timezone: str = "UTC"
    currency: str = "USD"
    frequency: Frequency = "1D"
    adjustment: Adjustment = "unknown"
    data_license: str = "unknown"
    dataset_version: str = "1"
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    imported_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    start: datetime | None = None
    end: datetime | None = None
    n_rows: int = 0
    fingerprint: str | None = None
    raw_fingerprint: str | None = None
    validation_status: Literal["passed", "passed_with_warnings", "failed", "not_run"] = "not_run"
    validation_summary: dict[str, int] = Field(default_factory=dict)
    transformations: list[TransformationRecord] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    notes: str = ""
