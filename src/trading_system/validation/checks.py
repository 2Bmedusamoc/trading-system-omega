"""OHLCV data-quality checks.

Each check returns zero or more ``ValidationIssue``. ERROR issues block
simulation (the risk engine refuses invalid data); WARNING issues are surfaced
in reports and the dashboard; INFO issues are informational.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np
import pandas as pd

from trading_system.core.errors import DataValidationError
from trading_system.core.schema import OHLCV_COLUMNS, PRICE_COLUMNS


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class ValidationIssue:
    check: str
    severity: Severity
    message: str
    count: int = 0
    examples: tuple[str, ...] = ()


@dataclass
class ValidationReport:
    n_rows: int
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity is Severity.WARNING]

    @property
    def status(self) -> str:
        if self.errors:
            return "failed"
        if self.warnings:
            return "passed_with_warnings"
        return "passed"

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def summary(self) -> dict[str, int]:
        return {s.value: sum(1 for i in self.issues if i.severity is s) for s in Severity}

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "check": i.check,
                    "severity": i.severity.value,
                    "count": i.count,
                    "message": i.message,
                    "examples": ", ".join(i.examples),
                }
                for i in self.issues
            ],
            columns=["check", "severity", "count", "message", "examples"],
        )

    def raise_if_invalid(self) -> None:
        if self.errors:
            msgs = "; ".join(f"{i.check}: {i.message}" for i in self.errors)
            raise DataValidationError(f"Dataset failed validation: {msgs}", self.errors)


def _examples(index: pd.Index, mask: np.ndarray | pd.Series, k: int = 5) -> tuple[str, ...]:
    sel = index[np.asarray(mask, dtype=bool)][:k]
    return tuple(str(x.date()) if hasattr(x, "date") else str(x) for x in sel)


def validate_ohlcv(
    df: pd.DataFrame,
    *,
    adjustment: str = "unknown",
    as_of: pd.Timestamp | None = None,
    max_staleness_days: int = 10,
    max_gap_days: int = 7,
    stale_run_length: int = 5,
    extreme_log_return: float = 0.4,
) -> ValidationReport:
    """Run all checks on a single-instrument daily OHLCV frame."""
    rep = ValidationReport(n_rows=len(df))
    add = rep.issues.append

    missing_cols = [c for c in OHLCV_COLUMNS if c not in df.columns]
    if missing_cols:
        add(ValidationIssue("schema", Severity.ERROR, f"Missing columns {missing_cols}"))
        return rep
    if len(df) == 0:
        add(ValidationIssue("empty", Severity.ERROR, "Dataset has no rows"))
        return rep
    if not isinstance(df.index, pd.DatetimeIndex):
        add(ValidationIssue("index_type", Severity.ERROR, "Index is not a DatetimeIndex"))
        return rep

    idx = df.index

    # Missing values
    for col in OHLCV_COLUMNS:
        m = df[col].isna().to_numpy()
        if m.any():
            add(
                ValidationIssue(
                    "missing_values",
                    Severity.ERROR,
                    f"{int(m.sum())} missing values in '{col}'",
                    int(m.sum()),
                    _examples(idx, m),
                )
            )
    # Non-finite
    vals = df[list(OHLCV_COLUMNS)].to_numpy(dtype=float)
    inf = np.isinf(vals).any(axis=1)
    if inf.any():
        add(
            ValidationIssue(
                "non_finite",
                Severity.ERROR,
                "Infinite values present",
                int(inf.sum()),
                _examples(idx, inf),
            )
        )

    # Duplicates and ordering
    dup = idx.duplicated(keep=False)
    if dup.any():
        add(
            ValidationIssue(
                "duplicate_timestamps",
                Severity.ERROR,
                "Duplicate timestamps",
                int(dup.sum()),
                _examples(idx, dup),
            )
        )
    if not idx.is_monotonic_increasing:
        bad = np.r_[False, np.diff(idx.asi8) < 0]
        add(
            ValidationIssue(
                "unordered_timestamps",
                Severity.ERROR,
                "Timestamps are not in chronological order",
                int(bad.sum()),
                _examples(idx, bad),
            )
        )

    # Price validity
    for col in PRICE_COLUMNS:
        m = (df[col] <= 0).to_numpy()
        if m.any():
            add(
                ValidationIssue(
                    "non_positive_price",
                    Severity.ERROR,
                    f"Non-positive values in '{col}'",
                    int(m.sum()),
                    _examples(idx, m),
                )
            )
    neg_vol = (df["volume"] < 0).to_numpy()
    if neg_vol.any():
        add(
            ValidationIssue(
                "negative_volume",
                Severity.ERROR,
                "Negative volume",
                int(neg_vol.sum()),
                _examples(idx, neg_vol),
            )
        )
    zero_vol = (df["volume"] == 0).to_numpy()
    if zero_vol.any():
        add(
            ValidationIssue(
                "zero_volume",
                Severity.WARNING,
                "Zero-volume bars (no simulated liquidity)",
                int(zero_vol.sum()),
                _examples(idx, zero_vol),
            )
        )

    # OHLC coherence (small tolerance for rounding)
    tol = 1e-9
    o, h, lo, c = (df[k].to_numpy(dtype=float) for k in PRICE_COLUMNS)
    with np.errstate(invalid="ignore"):
        bad_hi = h + tol < np.maximum.reduce([o, c, lo])
        bad_lo = lo - tol > np.minimum.reduce([o, c, h])
    bad = bad_hi | bad_lo
    if bad.any():
        add(
            ValidationIssue(
                "ohlc_inconsistent",
                Severity.ERROR,
                "High/low not bounding open/close",
                int(bad.sum()),
                _examples(idx, bad),
            )
        )

    # Temporal coherence
    if idx.is_monotonic_increasing and len(idx) > 1:
        intraday = idx.normalize() != idx
        if intraday.any():
            add(
                ValidationIssue(
                    "frequency",
                    Severity.WARNING,
                    "Timestamps with intraday time component in a daily dataset",
                    int(intraday.sum()),
                    _examples(idx, intraday),
                )
            )
        weekend = idx.day_of_week >= 5
        if weekend.any():
            add(
                ValidationIssue(
                    "weekend_bars",
                    Severity.WARNING,
                    "Bars dated on weekends",
                    int(weekend.sum()),
                    _examples(idx, weekend),
                )
            )
        gaps = np.diff(idx.as_unit("ns").asi8) / 86_400e9
        big = np.r_[False, gaps > max_gap_days]
        if big.any():
            add(
                ValidationIssue(
                    "calendar_gaps",
                    Severity.WARNING,
                    f"Gaps longer than {max_gap_days} calendar days",
                    int(big.sum()),
                    _examples(idx, big),
                )
            )
        if len(gaps) >= 40:
            half = len(gaps) // 2
            m1, m2 = np.median(gaps[:half]), np.median(gaps[half:])
            if m1 > 0 and (m2 / m1 > 2 or m1 / m2 > 2):
                add(
                    ValidationIssue(
                        "frequency_change",
                        Severity.WARNING,
                        f"Median bar spacing changes from {m1:.1f} to {m2:.1f} days",
                    )
                )

        # Stale data: repeated identical closes
        same = np.r_[False, np.diff(c) == 0]
        run = 0
        stale = np.zeros(len(c), dtype=bool)
        for i, s in enumerate(same):
            run = run + 1 if s else 0
            if run >= stale_run_length - 1:
                stale[i] = True
        if stale.any():
            add(
                ValidationIssue(
                    "stale_prices",
                    Severity.WARNING,
                    f"Close unchanged for >= {stale_run_length} consecutive bars",
                    int(stale.sum()),
                    _examples(idx, stale),
                )
            )

        # Extreme moves (possible unadjusted split / bad tick)
        with np.errstate(divide="ignore", invalid="ignore"):
            lr = np.abs(np.diff(np.log(c)))
        ext = np.r_[False, lr > extreme_log_return]
        if ext.any():
            add(
                ValidationIssue(
                    "extreme_returns",
                    Severity.WARNING,
                    f"|log return| > {extreme_log_return}: possible unadjusted "
                    "corporate action or bad tick",
                    int(ext.sum()),
                    _examples(idx, ext),
                )
            )

    if as_of is not None and len(idx):
        age = (pd.Timestamp(as_of) - idx.max()).days
        if age > max_staleness_days:
            add(
                ValidationIssue(
                    "stale_dataset",
                    Severity.WARNING,
                    f"Last bar is {age} days older than {pd.Timestamp(as_of).date()}",
                )
            )

    if adjustment == "unknown":
        add(
            ValidationIssue(
                "adjustment_unknown",
                Severity.WARNING,
                "Price adjustment methodology is unknown; mixing adjusted and "
                "unadjusted prices biases returns",
            )
        )
    return rep
