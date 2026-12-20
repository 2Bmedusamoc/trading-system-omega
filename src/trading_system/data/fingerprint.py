"""Deterministic dataset fingerprints (independent of file format / library version)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from trading_system.core.schema import OHLCV_COLUMNS


def fingerprint_frame(df: pd.DataFrame) -> str:
    """SHA-256 over the index (ns since epoch) and OHLCV values as little-endian float64."""
    h = hashlib.sha256()
    idx = pd.DatetimeIndex(df.index).as_unit("ns").asi8.astype("<i8")
    h.update(idx.tobytes())
    for col in OHLCV_COLUMNS:
        if col in df.columns:
            h.update(col.encode())
            h.update(np.ascontiguousarray(df[col].to_numpy(dtype="<f8")).tobytes())
    return h.hexdigest()


def fingerprint_file(path: str | Path) -> str:
    """SHA-256 of a raw file's bytes."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
