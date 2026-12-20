"""Study pipeline with an offline fake provider (no network in tests)."""

import json
import zipfile

import pytest

from trading_system.config.paths import ProjectPaths
from trading_system.data.providers.base import PROVIDERS, DownloadResult
from trading_system.data.synthetic import SyntheticSpec, generate_synthetic_ohlcv
from trading_system.research import StudyConfig, ingest_study, run_study


@pytest.fixture(autouse=True)
def fake_provider():
    def factory():
        def fetch(ticker, start, end):
            seed = sum(map(ord, ticker))
            df = generate_synthetic_ohlcv(SyntheticSpec(n_days=1800, seed=seed, start="2010-01-04"))
            return DownloadResult(
                ticker=ticker, data=df, source="fake", adjustment="synthetic", data_license="test"
            )

        return fetch

    PROVIDERS["fake"] = factory
    yield
    PROVIDERS.pop("fake", None)


def cfg(**kw):
    base = {
        "name": "t",
        "provider": "fake",
        "tickers": ["AAA", "BBB", "CCC"],
        "start": "2010-01-01",
        "train_years": 2,
        "test_years": 1,
        "min_history_years": 3,
        "strategies": [
            {"id": "momentum_trend", "grid": {"fast_window": [20, 50], "slow_window": [100]}},
            {"id": "mean_reversion_zscore", "grid": {"window": [20], "entry_z": [-2.0]}},
        ],
    }
    base.update(kw)
    return StudyConfig.model_validate(base)


def test_study_end_to_end(tmp_path):
    paths = ProjectPaths(tmp_path)
    meta = run_study(cfg(), paths=paths)
    z = meta["export_zip"]
    names = set(zipfile.ZipFile(z).namelist())
    assert {
        "study_summary.json",
        "oos_summary.csv",
        "data_manifest.json",
        "log.txt",
        "folds_momentum_trend.csv",
        "trials_momentum_trend.csv",
        "oos_equity_normalised.csv",
    } <= names
    # derived results only: no raw OHLCV columns anywhere in the export
    with zipfile.ZipFile(z) as zf:
        for n in names:
            if n.endswith(".csv"):
                header = zf.read(n).decode().splitlines()[0].lower().split(",")
                assert not {"open", "high", "low", "volume"} & set(header), n
    s = json.loads((tmp_path / "exports" / meta["run_id"] / "study_summary.json").read_text())
    strategies = {r["strategy"] for r in s["oos_summary"]}
    assert {"momentum_trend", "mean_reversion_zscore", "buy_and_hold", "cash"} <= strategies
    assert s["holdout"] is not None and s["holdout_evaluated"] is False
    assert s["strategies"]["momentum_trend"]["n_trials"] == 2 * s["n_folds"]
    # ingest on "the other side"
    got = ingest_study(z, paths)
    assert got["run_id"] == meta["run_id"]


def test_folds_never_train_on_test_period(tmp_path):
    meta = run_study(cfg(), paths=ProjectPaths(tmp_path), export=False)
    import pandas as pd

    folds = pd.read_csv(f"{meta['export_dir']}/folds_momentum_trend.csv")
    assert (pd.to_datetime(folds["train_end"]) < pd.to_datetime(folds["test_start"])).all()
    dev_end = pd.Timestamp(meta["development"][1])
    assert (pd.to_datetime(folds["test_end"]) <= dev_end).all()  # hold-out untouched


def test_holdout_used_once(tmp_path):
    paths = ProjectPaths(tmp_path)
    first = run_study(cfg(), paths=paths, evaluate_holdout=True, export=False)
    assert first["holdout_result"]["status"] == "evaluated"
    assert first["holdout_result"]["independent"] is True
    second = run_study(cfg(), paths=paths, evaluate_holdout=True, export=False)
    assert second["holdout_result"]["status"].startswith("refused")
    forced = run_study(cfg(), paths=paths, evaluate_holdout=True, force_holdout=True, export=False)
    assert forced["holdout_result"]["independent"] is False


def test_cached_data_and_exclusion(tmp_path):
    paths = ProjectPaths(tmp_path)
    run_study(cfg(), paths=paths, export=False)
    cached = run_study(cfg(refresh_data=False), paths=paths, export=False)
    assert len(cached["tickers_used"]) == 3
    from trading_system.core.errors import OmegaError

    with pytest.raises(OmegaError):
        run_study(cfg(refresh_data=False, min_history_years=50), paths=paths, export=False)
