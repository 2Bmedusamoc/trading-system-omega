"""Vertical slice: synthetic data -> CSV import -> backtest -> registry -> report (CLI)."""

from pathlib import Path

from trading_system.cli import main
from trading_system.experiments import ExperimentRegistry

FIX = Path(__file__).parents[1] / "fixtures" / "sample_prices.csv"


def test_cli_vertical_slice(tmp_path, capsys):
    root = ["--root", str(tmp_path)]
    assert main([*root, "sample-data"]) == 0
    assert (
        main(
            [
                *root,
                "import-csv",
                str(FIX),
                "--dataset-id",
                "FIX",
                "--instrument",
                "XYZ",
                "--adjustment",
                "split",
            ]
        )
        == 0
    )
    assert main([*root, "validate", "SYNTH_DAILY"]) == 0
    assert main([*root, "datasets"]) == 0
    assert main([*root, "strategies"]) == 0
    for sid in ("momentum_trend", "mean_reversion_zscore"):
        assert main([*root, "backtest", "--strategy", sid, "--dataset-id", "SYNTH_DAILY"]) == 0
    recs = ExperimentRegistry(tmp_path / "experiments" / "results").list()
    assert len(recs) == 2
    for r in recs:
        assert r.dataset_fingerprint and r.provenance["software"]["package_version"]
        assert (tmp_path / "reports" / f"{r.experiment_id}.html").exists()
        assert "buy_and_hold" in r.benchmark_metrics
    html = (tmp_path / "reports" / f"{recs[0].experiment_id}.html").read_text("utf-8")
    assert "SIMULATION ONLY" in html
    assert main([*root, "experiments"]) == 0
    out = capsys.readouterr().out
    assert "SIMULATION ONLY" in out


def test_config_file_backtest(tmp_path):
    root = ["--root", str(tmp_path)]
    main([*root, "sample-data"])
    cfg = Path(__file__).parents[2] / "experiments" / "configurations"
    for f in sorted(cfg.glob("*.toml")):
        assert main([*root, "backtest", "--config", str(f), "--no-record"]) == 0


def test_registry_conclusion_update_is_append_only(tmp_path):
    root = ["--root", str(tmp_path)]
    main([*root, "sample-data"])
    main([*root, "backtest", "--strategy", "momentum_trend", "--dataset-id", "SYNTH_DAILY"])
    reg = ExperimentRegistry(tmp_path / "experiments" / "results")
    rec = reg.list()[0]
    reg.update_conclusion(rec.experiment_id, "Rejected on synthetic data.")
    assert len(reg.list()) == 1
    assert reg.get(rec.experiment_id).conclusion == "Rejected on synthetic data."
    assert reg.get(rec.experiment_id).metrics == rec.metrics
    assert len(reg.index.read_text().splitlines()) == 2


def test_cli_portfolio(tmp_path):
    root = ["--root", str(tmp_path)]
    assert main([*root, "sample-universe", "--n", "3"]) == 0
    assert (
        main(
            [
                *root,
                "portfolio-backtest",
                "--dataset-ids",
                "SYNTH_U0,SYNTH_U1,SYNTH_U2",
                "--strategy",
                "momentum_trend",
                "--max-position-weight",
                "0.4",
            ]
        )
        == 0
    )
    rec = ExperimentRegistry(tmp_path / "experiments" / "results").list()[0]
    assert "portfolio" in rec.tags and len(rec.provenance["instruments"]) == 3
    assert rec.metrics["n_trials_same_dataset"] == 1 and "dsr" in rec.metrics
