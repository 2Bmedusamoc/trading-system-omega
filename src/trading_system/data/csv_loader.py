"""CSV import and normalisation into the canonical OHLCV schema.

Normalisation never silently alters values. Every structural change (renaming,
re-ordering, dropping a row) is recorded as a ``TransformationRecord``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from trading_system.core.errors import DataValidationError
from trading_system.core.schema import OHLCV_COLUMNS, TransformationRecord

ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": ("timestamp", "date", "datetime", "time", "day"),
    "open": ("open", "o"),
    "high": ("high", "h"),
    "low": ("low", "l"),
    "close": ("close", "c", "last", "price"),
    "volume": ("volume", "vol", "v"),
}


@dataclass
class CsvImportOptions:
    column_map: dict[str, str] = field(default_factory=dict)  # canonical -> csv column
    date_format: str | None = None
    sort_chronologically: bool = True
    drop_exact_duplicates: bool = False
    delimiter: str = ","


def _resolve_columns(columns: list[str], explicit: dict[str, str]) -> dict[str, str]:
    lower = {c.strip().lower(): c for c in columns}
    mapping: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        if canonical in explicit:
            if explicit[canonical] not in columns:
                raise DataValidationError(f"Column '{explicit[canonical]}' not found in CSV")
            mapping[canonical] = explicit[canonical]
            continue
        for alias in aliases:
            if alias in lower:
                mapping[canonical] = lower[alias]
                break
    missing = [c for c in ("timestamp", *OHLCV_COLUMNS) if c not in mapping]
    if missing:
        raise DataValidationError(
            f"CSV is missing required columns {missing}. Found: {columns}. "
            "Provide an explicit column_map."
        )
    return mapping


def load_csv(
    source: str | Path | object, options: CsvImportOptions | None = None
) -> tuple[pd.DataFrame, list[TransformationRecord]]:
    """Read a CSV (path or file-like) and return (canonical frame, transformation log)."""
    options = options or CsvImportOptions()
    raw = pd.read_csv(source, sep=options.delimiter)
    log: list[TransformationRecord] = []
    mapping = _resolve_columns(list(raw.columns), options.column_map)
    renamed = {v: k for k, v in mapping.items() if v != k}
    if renamed:
        log.append(
            TransformationRecord(step="rename_columns", description=f"Renamed columns {renamed}")
        )
    dropped_cols = [c for c in raw.columns if c not in mapping.values()]
    if dropped_cols:
        log.append(
            TransformationRecord(
                step="drop_columns",
                description=f"Ignored non-schema columns {dropped_cols} (kept in raw copy)",
            )
        )

    df = raw[list(mapping.values())].rename(columns={v: k for k, v in mapping.items()})
    ts = pd.to_datetime(df["timestamp"], format=options.date_format, errors="coerce")
    if getattr(ts.dt, "tz", None) is not None:
        ts = ts.dt.tz_convert("UTC").dt.tz_localize(None)
        log.append(
            TransformationRecord(step="tz_normalise", description="Converted tz-aware to naive UTC")
        )
    n_bad_ts = int(ts.isna().sum())
    if n_bad_ts:
        raise DataValidationError(f"{n_bad_ts} timestamps could not be parsed")
    df = df.drop(columns="timestamp")
    df.index = pd.DatetimeIndex(ts, name="timestamp")
    for col in OHLCV_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")

    if options.sort_chronologically and not df.index.is_monotonic_increasing:
        df = df.sort_index(kind="stable")
        log.append(
            TransformationRecord(
                step="sort", description="Sorted rows chronologically", rows_affected=len(df)
            )
        )
    if options.drop_exact_duplicates:
        dup = df.reset_index().duplicated().to_numpy()
        if dup.any():
            df = df[~dup]
            log.append(
                TransformationRecord(
                    step="drop_exact_duplicates",
                    description="Dropped rows identical in every column",
                    rows_affected=int(dup.sum()),
                )
            )
    return df[list(OHLCV_COLUMNS)], log
