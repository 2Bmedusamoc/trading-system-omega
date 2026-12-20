from pathlib import Path

import pandas as pd
import pytest

from trading_system.core.errors import DataValidationError, OmegaError
from trading_system.data import CsvImportOptions, DatasetStore, load_csv
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv

FIX = Path(__file__).parents[1] / "fixtures" / "sample_prices.csv"


def test_load_csv_aliases_and_sort_logged():
    df, log = load_csv(FIX)
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.index.is_monotonic_increasing
    steps = {t.step for t in log}
    assert {"rename_columns", "drop_columns", "sort"} <= steps
    assert df.loc["2024-01-04", "close"] == 102.0  # 'Close', not 'Adj Close'


def test_load_csv_missing_column(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("date,close\n2024-01-01,1\n")
    with pytest.raises(DataValidationError):
        load_csv(p)


def test_load_csv_bad_dates(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("date,open,high,low,close,volume\nnotadate,1,1,1,1,1\n")
    with pytest.raises(DataValidationError):
        load_csv(p)


def test_load_csv_explicit_map(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("d;o;h;l;c;v\n2024-01-02;1;2;0.5;1.5;10\n")
    df, _ = load_csv(
        p,
        CsvImportOptions(
            delimiter=";",
            column_map={
                "timestamp": "d",
                "open": "o",
                "high": "h",
                "low": "l",
                "close": "c",
                "volume": "v",
            },
        ),
    )
    assert df["close"].iloc[0] == 1.5


def test_store_roundtrip_and_provenance(tmp_path):
    store = DatasetStore(tmp_path)
    meta, rep = store.import_csv(FIX, dataset_id="TEST", instrument="XYZ", adjustment="split")
    assert rep.is_valid
    assert (tmp_path / "raw" / "TEST" / FIX.name).exists()  # raw preserved
    loaded = store.load("TEST")
    assert len(loaded) == 5 and meta.n_rows == 5
    m2 = store.metadata("TEST")
    assert m2.fingerprint == meta.fingerprint and m2.raw_fingerprint
    assert m2.transformations and m2.validation_status in ("passed", "passed_with_warnings")
    with pytest.raises(OmegaError):
        store.import_csv(FIX, dataset_id="TEST", instrument="XYZ")  # no silent overwrite


def test_store_detects_tampering(tmp_path):
    store = DatasetStore(tmp_path)
    store.create_synthetic("S", SyntheticSpec(n_days=50))
    p = tmp_path / "processed" / "S.parquet"
    df = pd.read_parquet(p)
    df.iloc[10, 3] *= 1.01
    df.to_parquet(p)
    with pytest.raises(OmegaError, match="Fingerprint"):
        store.load("S")


def test_store_query_duckdb(tmp_path):
    store = DatasetStore(tmp_path)
    store.create_synthetic("S", SyntheticSpec(n_days=60))
    out = store.query("SELECT dataset_id, count(*) AS n FROM bars GROUP BY 1")
    assert out["n"].iloc[0] == 60


def test_invalid_dataset_id(tmp_path):
    with pytest.raises(OmegaError):
        DatasetStore(tmp_path).load("../etc")


def test_synthetic_deterministic():
    a = generate_synthetic_ohlcv(SyntheticSpec(n_days=100, seed=3))
    b = generate_synthetic_ohlcv(SyntheticSpec(n_days=100, seed=3))
    pd.testing.assert_frame_equal(a, b)
