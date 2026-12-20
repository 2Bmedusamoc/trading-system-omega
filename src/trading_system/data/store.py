"""File-based dataset store.

Layout (relative to the project data directory)::

    raw/<dataset_id>/<original file>     immutable copy of the imported source
    processed/<dataset_id>.parquet       canonical normalised OHLCV
    metadata/<dataset_id>.json           provenance (DatasetMetadata)

Parquet is the storage format; DuckDB is used only as a query engine over the
Parquet files (no second copy of the data). See docs/DECISIONS.md (ADR-004).
"""

from __future__ import annotations

import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd

from trading_system.core.errors import OmegaError
from trading_system.core.schema import DatasetMetadata, TransformationRecord
from trading_system.data.csv_loader import CsvImportOptions, load_csv
from trading_system.data.fingerprint import fingerprint_file, fingerprint_frame
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv
from trading_system.validation.checks import ValidationReport, validate_ohlcv

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")


def _check_id(dataset_id: str) -> str:
    if not _ID_RE.match(dataset_id):
        raise OmegaError(f"Invalid dataset id '{dataset_id}' (letters, digits, _ . - only)")
    return dataset_id


class DatasetStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.raw_dir = self.root / "raw"
        self.processed_dir = self.root / "processed"
        self.meta_dir = self.root / "metadata"
        for d in (self.raw_dir, self.processed_dir, self.meta_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ paths
    def _parquet(self, dataset_id: str) -> Path:
        return self.processed_dir / f"{_check_id(dataset_id)}.parquet"

    def _meta(self, dataset_id: str) -> Path:
        return self.meta_dir / f"{_check_id(dataset_id)}.json"

    # ------------------------------------------------------------------ write
    def save(
        self, df: pd.DataFrame, metadata: DatasetMetadata, *, overwrite: bool = False
    ) -> DatasetMetadata:
        """Validate and persist a canonical frame with its metadata."""
        path = self._parquet(metadata.dataset_id)
        if path.exists() and not overwrite:
            raise OmegaError(
                f"Dataset '{metadata.dataset_id}' already exists. Use a new dataset_id or "
                "dataset_version to preserve the original."
            )
        report = validate_ohlcv(df, adjustment=metadata.adjustment)
        meta = metadata.model_copy(
            update={
                "n_rows": len(df),
                "start": df.index.min().to_pydatetime() if len(df) else None,
                "end": df.index.max().to_pydatetime() if len(df) else None,
                "fingerprint": fingerprint_frame(df),
                "validation_status": report.status,
                "validation_summary": report.summary(),
            }
        )
        df.to_parquet(path, engine="pyarrow")
        self._meta(meta.dataset_id).write_text(meta.model_dump_json(indent=2), encoding="utf-8")
        return meta

    def import_csv(
        self,
        source_path: str | Path,
        *,
        dataset_id: str,
        instrument: str,
        source: str = "local_csv",
        timezone: str = "UTC",
        currency: str = "USD",
        adjustment: str = "unknown",
        data_license: str = "unknown",
        options: CsvImportOptions | None = None,
        overwrite: bool = False,
    ) -> tuple[DatasetMetadata, ValidationReport]:
        """Copy the raw file, normalise it, validate it and store it."""
        source_path = Path(source_path)
        raw_dest = self.raw_dir / _check_id(dataset_id)
        if raw_dest.exists() and not overwrite:
            raise OmegaError(f"Raw data for '{dataset_id}' already exists")
        df, log = load_csv(source_path, options)
        raw_dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, raw_dest / source_path.name)
        report = validate_ohlcv(df, adjustment=adjustment)
        meta = DatasetMetadata(
            dataset_id=dataset_id,
            instrument=instrument,
            source=source,
            source_path=str(source_path.name),
            timezone=timezone,
            currency=currency,
            adjustment=adjustment,  # type: ignore[arg-type]
            data_license=data_license,
            raw_fingerprint=fingerprint_file(source_path),
            transformations=log,
        )
        meta = self.save(df, meta, overwrite=overwrite)
        return meta, report

    def save_download(self, result, *, dataset_id: str | None = None) -> DatasetMetadata:
        """Persist a provider ``DownloadResult``; never overwrites a different version.

        If ``dataset_id`` exists with the same fingerprint it is reused; if the data
        changed (new bars, revised history) a new version ``<id>__vYYYYMMDD[_n]`` is
        created so earlier experiments stay reproducible.
        """
        base_id = dataset_id or result.ticker.replace("^", "IDX_").replace("=", "_")
        df = result.data
        fp = fingerprint_frame(df)
        candidate, n = base_id, 1
        while self.exists(candidate):
            if self.metadata(candidate).fingerprint == fp:
                return self.metadata(candidate)
            stamp = result.retrieved_at.strftime("%Y%m%d")
            candidate = f"{base_id}__v{stamp}" + (f"_{n}" if n > 1 else "")
            n += 1
        meta = DatasetMetadata(
            dataset_id=candidate,
            instrument=result.ticker,
            source=result.source,
            timezone=result.timezone,
            currency=result.currency,
            adjustment=result.adjustment,  # type: ignore[arg-type]
            data_license=result.data_license,
            retrieved_at=result.retrieved_at,
            notes="; ".join(result.notes),
            limitations=["Downloaded data: verify against a second source before relying on it."],
        )
        return self.save(df, meta)

    def latest_for(self, instrument: str) -> DatasetMetadata | None:
        """Most recently imported dataset for an instrument."""
        cands = [m for m in self.list() if m.instrument == instrument]
        return max(cands, key=lambda m: m.imported_at) if cands else None

    def create_synthetic(
        self,
        dataset_id: str = "SYNTH_DAILY",
        spec: SyntheticSpec | None = None,
        *,
        overwrite: bool = False,
    ) -> DatasetMetadata:
        spec = spec or SyntheticSpec()
        df = generate_synthetic_ohlcv(spec)
        meta = DatasetMetadata(
            dataset_id=dataset_id,
            instrument="SYNTH",
            source="synthetic_generator",
            adjustment="synthetic",
            data_license="generated (no third-party data)",
            retrieved_at=datetime.now(UTC),
            transformations=[
                TransformationRecord(step="generate", description=f"Generated with {spec}")
            ],
            limitations=[
                "Synthetic regime-switching random walk; not representative of any market.",
            ],
        )
        return self.save(df, meta, overwrite=overwrite)

    # ------------------------------------------------------------------ read
    def list(self) -> list[DatasetMetadata]:
        out = []
        for p in sorted(self.meta_dir.glob("*.json")):
            out.append(DatasetMetadata.model_validate_json(p.read_text(encoding="utf-8")))
        return out

    def exists(self, dataset_id: str) -> bool:
        return self._parquet(dataset_id).exists()

    def metadata(self, dataset_id: str) -> DatasetMetadata:
        p = self._meta(dataset_id)
        if not p.exists():
            raise OmegaError(f"Unknown dataset '{dataset_id}'")
        return DatasetMetadata.model_validate_json(p.read_text(encoding="utf-8"))

    def load(self, dataset_id: str, *, verify: bool = True) -> pd.DataFrame:
        p = self._parquet(dataset_id)
        if not p.exists():
            raise OmegaError(f"Unknown dataset '{dataset_id}'")
        df = pd.read_parquet(p, engine="pyarrow")
        if verify:
            meta = self.metadata(dataset_id)
            if meta.fingerprint and fingerprint_frame(df) != meta.fingerprint:
                raise OmegaError(
                    f"Fingerprint mismatch for '{dataset_id}': processed file was modified"
                )
        return df

    def query(self, sql: str) -> pd.DataFrame:
        """Run SQL with DuckDB. The view ``bars`` exposes all processed datasets (long format)."""
        con = duckdb.connect()
        try:
            files = sorted(self.processed_dir.glob("*.parquet"))
            if files:
                parts = [
                    f"SELECT '{f.stem}' AS dataset_id, * FROM read_parquet('{f.as_posix()}')"
                    for f in files
                ]
                con.execute("CREATE VIEW bars AS " + " UNION ALL ".join(parts))
            return con.execute(sql).df()
        finally:
            con.close()
