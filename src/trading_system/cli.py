"""Command-line interface: ``omega <command>`` (or ``python -m trading_system``).

SIMULATION ONLY. No command can reach a broker, exchange or financial account.
"""

from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from trading_system import SIMULATION_DISCLAIMER
from trading_system.analytics.metrics import compute_metrics, metrics_table
from trading_system.backtesting.engine import run_with_benchmarks
from trading_system.config.paths import ProjectPaths
from trading_system.config.settings import BacktestConfig, load_backtest_config
from trading_system.data.store import DatasetStore
from trading_system.experiments.registry import ExperimentRegistry
from trading_system.reporting.html_report import write_html_report
from trading_system.strategies import list_strategies
from trading_system.validation.checks import validate_ohlcv


def _paths(args: argparse.Namespace) -> ProjectPaths:
    from pathlib import Path

    return ProjectPaths(Path(args.root).resolve()) if args.root else ProjectPaths.default()


def cmd_sample(args: argparse.Namespace) -> int:
    store = DatasetStore(_paths(args).data)
    meta = store.create_synthetic(args.dataset_id, overwrite=args.overwrite)
    print(
        f"Created {meta.dataset_id}: {meta.n_rows} bars {meta.start:%Y-%m-%d} → "
        f"{meta.end:%Y-%m-%d}, validation={meta.validation_status}"
    )
    return 0


def cmd_sample_universe(args: argparse.Namespace) -> int:
    from trading_system.data.synthetic import SyntheticSpec

    store = DatasetStore(_paths(args).data)
    for k in range(args.n):
        ds_id = f"SYNTH_U{k}"
        spec = SyntheticSpec(seed=100 + k, start_price=50.0 + 25 * k)
        meta = store.create_synthetic(ds_id, spec, overwrite=args.overwrite)
        print(f"Created {meta.dataset_id}: {meta.n_rows} bars (seed {spec.seed})")
    return 0


def cmd_portfolio(args: argparse.Namespace) -> int:
    from trading_system.backtesting.engine import run_portfolio_backtest

    paths = _paths(args)
    store = DatasetStore(paths.data)
    ids = [x.strip() for x in args.dataset_ids.split(",") if x.strip()]
    metas = {store.metadata(i).instrument + ":" + i: store.metadata(i) for i in ids}
    data = {k: store.load(m.dataset_id) for k, m in metas.items()}
    params = json.loads(args.params) if args.params else {}
    from trading_system.config.settings import RiskLimits

    cfg = BacktestConfig(
        strategy_id=args.strategy,
        strategy_params=params,
        dataset_id=",".join(ids),
        risk=RiskLimits(max_position_weight=args.max_position_weight),
    )
    results = {args.strategy: run_portfolio_backtest(data, cfg, dataset_metas=metas)}
    for b in ("cash", "buy_and_hold"):
        bcfg = cfg.model_copy(update={"strategy_id": b, "strategy_params": {}})
        results[b] = run_portfolio_backtest(data, bcfg, dataset_metas=metas)
    reports = {
        k: compute_metrics(
            r.equity_curve, round_trips=r.round_trips, fills=r.fills, weights=r.equity["weight"]
        )
        for k, r in results.items()
    }
    pd.set_option("display.width", 160)
    print(SIMULATION_DISCLAIMER)
    print("Benchmark 'buy_and_hold' here = equal-weight book rebalanced on 1% drift.")
    print(metrics_table(reports).to_string())
    exp_id = None
    if not args.no_record:
        rec = ExperimentRegistry(paths.experiments).record(
            results, strategy_key=args.strategy, tags=["portfolio"]
        )
        exp_id = rec.experiment_id
        print(f"Recorded experiment {exp_id}")
    out = write_html_report(
        results, paths.reports / f"{exp_id or 'portfolio'}.html", experiment_id=exp_id
    )
    print(f"Report: {out}")
    return 3 if results[args.strategy].halted else 0


def cmd_fetch(args: argparse.Namespace) -> int:
    from trading_system.data.providers import get_provider

    store = DatasetStore(_paths(args).data)
    fetch = get_provider(args.provider)
    rc = 0
    for tk in args.tickers:
        try:
            meta = store.save_download(fetch(tk, args.start, args.end))
            print(
                f"{tk}: {meta.dataset_id} {meta.n_rows} bars {meta.start:%Y-%m-%d}→"
                f"{meta.end:%Y-%m-%d} validation={meta.validation_status}"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"{tk}: FAILED {exc}", file=sys.stderr)
            rc = 2
    return rc


def cmd_study(args: argparse.Namespace) -> int:
    from trading_system.research import load_study_config, run_study

    cfg = load_study_config(args.config)
    if args.no_refresh:
        cfg = cfg.model_copy(update={"refresh_data": False})
    meta = run_study(
        cfg, paths=_paths(args), evaluate_holdout=args.holdout, force_holdout=args.force_holdout
    )
    print(f"\nExport to send back: {meta['export_zip']}")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    from trading_system.research import ingest_study

    s = ingest_study(args.zip, _paths(args))
    pd.set_option("display.width", 160)
    print(f"{s['run_id']} — {s['study']['name']} — tickers {s['tickers_used']}")
    print(
        f"development {s['development']}, hold-out {s['holdout']} "
        f"(evaluated: {s['holdout_evaluated']})"
    )
    print(pd.DataFrame(s["oos_summary"]).round(4).to_string(index=False))
    print(f"Unpacked to {s['imported_to']}")
    return 0


def cmd_export_pine(args: argparse.Namespace) -> int:
    from trading_system.export import PINE_STRATEGIES, export_pine

    out = _paths(args).root / "pine"
    ids = list(PINE_STRATEGIES) if args.all else [args.strategy]
    params = json.loads(args.params) if args.params else {}
    for sid in ids:
        path = export_pine(sid, params if not args.all else None, out_dir=out)
        print(f"{sid}: {path}")
    print("Paste a file into TradingView > Pine Editor > Add to chart (research/alerts only).")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    store = DatasetStore(_paths(args).data)
    meta, rep = store.import_csv(
        args.csv,
        dataset_id=args.dataset_id,
        instrument=args.instrument,
        adjustment=args.adjustment,
        currency=args.currency,
        timezone=args.timezone,
        data_license=args.license,
        overwrite=args.overwrite,
    )
    print(f"Imported {meta.dataset_id} ({meta.n_rows} rows), validation={rep.status}")
    if rep.issues:
        print(rep.to_frame().to_string(index=False))
    return 0 if rep.is_valid else 2


def cmd_validate(args: argparse.Namespace) -> int:
    store = DatasetStore(_paths(args).data)
    meta = store.metadata(args.dataset_id)
    rep = validate_ohlcv(store.load(args.dataset_id), adjustment=meta.adjustment)
    print(f"{args.dataset_id}: {rep.status}")
    if rep.issues:
        print(rep.to_frame().to_string(index=False))
    return 0 if rep.is_valid else 2


def cmd_datasets(args: argparse.Namespace) -> int:
    for m in DatasetStore(_paths(args).data).list():
        print(
            f"{m.dataset_id:20s} {m.instrument:10s} {m.n_rows:6d} rows  "
            f"{m.start:%Y-%m-%d}→{m.end:%Y-%m-%d}  {m.validation_status}  src={m.source}"
        )
    return 0


def cmd_strategies(args: argparse.Namespace) -> int:
    for cls in list_strategies():
        s = cls.spec
        print(f"{s.strategy_id:24s} [{s.status}] {s.name}")
    return 0


def cmd_backtest(args: argparse.Namespace) -> int:
    paths = _paths(args)
    if args.config:
        cfg = load_backtest_config(args.config)
    else:
        params = json.loads(args.params) if args.params else {}
        cfg = BacktestConfig(
            strategy_id=args.strategy,
            strategy_params=params,
            dataset_id=args.dataset_id,
            benchmarks=("cash", "buy_and_hold", "simple_momentum"),
        )
    if not cfg.dataset_id:
        print("A dataset_id is required (in the config or via --dataset-id)", file=sys.stderr)
        return 2
    store = DatasetStore(paths.data)
    meta = store.metadata(cfg.dataset_id)
    data = store.load(cfg.dataset_id)
    results = run_with_benchmarks(data, cfg, instrument=meta.instrument, dataset_meta=meta)
    reports = {
        k: compute_metrics(
            r.equity_curve, round_trips=r.round_trips, fills=r.fills, weights=r.equity["weight"]
        )
        for k, r in results.items()
    }
    pd.set_option("display.width", 160)
    print(SIMULATION_DISCLAIMER)
    print(metrics_table(reports).to_string())
    exp_id = None
    if not args.no_record:
        rec = ExperimentRegistry(paths.experiments).record(results, strategy_key=cfg.strategy_id)
        exp_id = rec.experiment_id
        print(f"Recorded experiment {exp_id}")
    out = write_html_report(
        results, paths.reports / f"{exp_id or 'backtest'}.html", experiment_id=exp_id
    )
    print(f"Report: {out}")
    main = results[cfg.strategy_id]
    if main.halted:
        print(f"SIMULATION HALTED: {main.halt_diagnostic}", file=sys.stderr)
        return 3
    return 0


def cmd_experiments(args: argparse.Namespace) -> int:
    df = ExperimentRegistry(_paths(args).experiments).to_frame()
    print("No experiments recorded." if df.empty else df.to_string(index=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="omega", description=f"Trading System Ω — {SIMULATION_DISCLAIMER}"
    )
    p.add_argument("--root", help="Project root (default: auto-detect / $OMEGA_HOME)")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("sample-data", help="Generate the seeded synthetic dataset")
    s.add_argument("--dataset-id", default="SYNTH_DAILY")
    s.add_argument("--overwrite", action="store_true")
    s.set_defaults(func=cmd_sample)

    s = sub.add_parser("sample-universe", help="Generate N seeded synthetic instruments")
    s.add_argument("--n", type=int, default=3)
    s.add_argument("--overwrite", action="store_true")
    s.set_defaults(func=cmd_sample_universe)

    s = sub.add_parser("portfolio-backtest", help="One strategy over several datasets (1/N)")
    s.add_argument("--dataset-ids", required=True, help="Comma-separated dataset ids")
    s.add_argument("--strategy", default="momentum_trend")
    s.add_argument("--params")
    s.add_argument("--max-position-weight", type=float, default=1.0)
    s.add_argument("--no-record", action="store_true")
    s.set_defaults(func=cmd_portfolio)

    s = sub.add_parser("fetch-data", help="Download daily history (runs on your machine)")
    s.add_argument("tickers", nargs="+")
    s.add_argument("--provider", default="yahoo", choices=["yahoo", "csv_folder"])
    s.add_argument("--start", default="2000-01-01")
    s.add_argument("--end")
    s.set_defaults(func=cmd_fetch)

    s = sub.add_parser("study", help="Real-data walk-forward study + export zip")
    s.add_argument("--config", default="studies/etf_core.toml")
    s.add_argument("--no-refresh", action="store_true", help="Use cached data only")
    s.add_argument(
        "--holdout",
        action="store_true",
        help="Evaluate the final hold-out ONCE (logged; refused if already used)",
    )
    s.add_argument("--force-holdout", action="store_true")
    s.set_defaults(func=cmd_study)

    s = sub.add_parser("ingest-study", help="Unpack a study export for analysis")
    s.add_argument("zip")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("export-pine", help="Export strategies to TradingView Pine Script v6")
    s.add_argument("--strategy", default="momentum_trend")
    s.add_argument("--params", help="JSON params (e.g. those chosen by a study)")
    s.add_argument("--all", action="store_true", help="Export every translatable strategy")
    s.set_defaults(func=cmd_export_pine)

    s = sub.add_parser("import-csv", help="Import and validate a CSV file")
    s.add_argument("csv")
    s.add_argument("--dataset-id", required=True)
    s.add_argument("--instrument", required=True)
    s.add_argument(
        "--adjustment", default="unknown", choices=["none", "split", "split_dividend", "unknown"]
    )
    s.add_argument("--currency", default="USD")
    s.add_argument("--timezone", default="UTC")
    s.add_argument("--license", default="unknown")
    s.add_argument("--overwrite", action="store_true")
    s.set_defaults(func=cmd_import)

    s = sub.add_parser("validate", help="Re-run data validation on a stored dataset")
    s.add_argument("dataset_id")
    s.set_defaults(func=cmd_validate)

    sub.add_parser("datasets", help="List datasets").set_defaults(func=cmd_datasets)
    sub.add_parser("strategies", help="List strategies").set_defaults(func=cmd_strategies)

    s = sub.add_parser("backtest", help="Run a simulation with benchmarks and record it")
    s.add_argument("--config", help="TOML config (experiments/configurations/*.toml)")
    s.add_argument("--strategy", default="momentum_trend")
    s.add_argument("--dataset-id")
    s.add_argument("--params", help="JSON, e.g. '{\"fast_window\": 20}'")
    s.add_argument("--no-record", action="store_true")
    s.add_argument(
        "--offline-report",
        action="store_true",
        help="Embed plotly.js in the HTML report (~5 MB) so it opens offline",
    )
    s.set_defaults(func=cmd_backtest)

    sub.add_parser("experiments", help="List recorded experiments").set_defaults(
        func=cmd_experiments
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
