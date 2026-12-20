"""Research study pipeline.

1. Data      download/refresh each ticker with a provider; validate; version in the store.
2. Split     common calendar → development period + final HOLD-OUT (untouched by default).
3. Train     per strategy: walk-forward grid search on the development period
             (parameters chosen on past windows only) → stitched out-of-sample returns.
4. Compare   benchmarks (cash, equal-weight buy & hold) on the same OOS windows.
5. Stats     PSR(0) of each OOS series; DSR across all strategies and trials of the study.
6. Export    zip of derived results only (no prices): metrics, folds, trials, OOS equity,
             data manifest (fingerprints, ranges, validation), environment, config, log.

Hold-out: ``run_study(..., evaluate_holdout=True)`` evaluates the parameters selected on
the full development period ONCE on the hold-out. Each use is logged in
``experiments/holdout_log.jsonl``; a second evaluation of the same study config is refused
unless ``force=True`` (and then flagged as no longer independent).
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import shutil
import tomllib
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from trading_system import SIMULATION_DISCLAIMER, __version__
from trading_system.analytics.metrics import compute_metrics
from trading_system.analytics.significance import (
    deflated_sharpe_ratio,
    probabilistic_sharpe_ratio,
)
from trading_system.backtesting.engine import run_portfolio_backtest
from trading_system.config.paths import ProjectPaths
from trading_system.config.settings import BacktestConfig, CostModel, ExecutionModel, RiskLimits
from trading_system.core.errors import OmegaError
from trading_system.data.providers import get_provider
from trading_system.data.store import DatasetStore
from trading_system.experiments.training import select_final_params, walk_forward_train
from trading_system.experiments.validation import walk_forward_folds
from trading_system.validation.checks import validate_ohlcv

TRADING_DAYS = 252


class StrategyStudy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    params: dict[str, Any] = Field(default_factory=dict)
    grid: dict[str, list[Any]] = Field(default_factory=dict)


class StudyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = "study"
    description: str = ""
    provider: str = "yahoo"
    tickers: list[str]
    start: str = "2005-01-01"
    end: str | None = None
    refresh_data: bool = True
    min_history_years: float = 5.0
    holdout_fraction: float = Field(0.2, ge=0.0, lt=0.6)
    train_years: float = Field(4.0, gt=0)
    test_years: float = Field(1.0, gt=0)
    embargo_days: int = Field(5, ge=0)
    anchored: bool = False
    objective: str = "sharpe"
    initial_capital: float = 100_000.0
    cash_rate_annual: float = 0.0
    max_position_weight: float = 0.25
    costs: CostModel = Field(default_factory=CostModel)
    execution: ExecutionModel = Field(
        default_factory=lambda: ExecutionModel(allow_fractional_shares=True)
    )
    strategies: list[StrategyStudy]

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:12]


def load_study_config(path: str | Path) -> StudyConfig:
    with Path(path).open("rb") as fh:
        return StudyConfig.model_validate(tomllib.load(fh))


class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def __call__(self, msg: str) -> None:
        line = f"[{datetime.now(UTC):%H:%M:%S}] {msg}"
        self.lines.append(line)
        print(line, flush=True)


def _json_default(o: Any) -> Any:
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not math.isfinite(o) else float(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    return str(o)


def _clean(v: Any) -> Any:
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def _load_data(cfg: StudyConfig, store: DatasetStore, log: _Log):
    datasets, metas, manifest = {}, {}, []
    fetch = get_provider(cfg.provider) if cfg.refresh_data else None
    for tk in cfg.tickers:
        meta = None
        if fetch is not None:
            try:
                res = fetch(tk, cfg.start, cfg.end)
                meta = store.save_download(res)
                log(
                    f"data {tk}: {meta.n_rows} bars {meta.start:%Y-%m-%d}→{meta.end:%Y-%m-%d} "
                    f"({meta.dataset_id}, {meta.validation_status})"
                )
            except Exception as exc:  # noqa: BLE001 - keep going with other tickers
                log(f"data {tk}: download failed: {exc}")
        if meta is None:
            meta = store.latest_for(tk)
            if meta is None:
                manifest.append({"ticker": tk, "status": "unavailable"})
                continue
            log(f"data {tk}: using cached {meta.dataset_id}")
        df = store.load(meta.dataset_id)
        df = df[df.index >= pd.Timestamp(cfg.start)]
        if cfg.end:
            df = df[df.index < pd.Timestamp(cfg.end)]
        rep = validate_ohlcv(df, adjustment=meta.adjustment)
        years = len(df) / TRADING_DAYS
        entry = {
            "ticker": tk,
            "dataset_id": meta.dataset_id,
            "fingerprint": meta.fingerprint,
            "source": meta.source,
            "license": meta.data_license,
            "adjustment": meta.adjustment,
            "currency": meta.currency,
            "start": str(df.index.min().date()) if len(df) else None,
            "end": str(df.index.max().date()) if len(df) else None,
            "n_bars": len(df),
            "validation": rep.status,
            "issues": rep.summary(),
            "issue_checks": sorted({i.check for i in rep.issues}),
        }
        if not rep.is_valid:
            entry["status"] = "excluded: validation errors"
            log(f"data {tk}: EXCLUDED (validation errors: {[i.check for i in rep.errors]})")
        elif years < cfg.min_history_years:
            entry["status"] = f"excluded: {years:.1f}y < {cfg.min_history_years}y history"
            log(f"data {tk}: EXCLUDED (only {years:.1f} years)")
        else:
            entry["status"] = "used"
            datasets[tk] = df
            metas[tk] = meta
        manifest.append(entry)
    if not datasets:
        raise OmegaError("No usable dataset: check tickers, network or the data/inbox folder")
    return datasets, metas, manifest


def run_study(
    cfg: StudyConfig,
    *,
    paths: ProjectPaths | None = None,
    evaluate_holdout: bool = False,
    force_holdout: bool = False,
    export: bool = True,
) -> dict[str, Any]:
    paths = paths or ProjectPaths.default()
    log = _Log()
    run_id = f"STUDY-{datetime.now(UTC):%Y%m%d-%H%M%S}-{cfg.fingerprint()}"
    out_dir = paths.root / "exports" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"{SIMULATION_DISCLAIMER} — {run_id} ({cfg.name})")

    store = DatasetStore(paths.data)
    datasets, metas, manifest = _load_data(cfg, store, log)
    tickers = list(datasets)

    # ---- common calendar & hold-out split (from the latest common start)
    common_start = max(df.index.min() for df in datasets.values())
    cal = pd.DatetimeIndex(sorted(set().union(*(df.index for df in datasets.values()))))
    cal = cal[cal >= common_start]
    cut = int(len(cal) * (1 - cfg.holdout_fraction))
    dev_end = cal[cut - 1]
    holdout = (cal[cut], cal[-1]) if cut < len(cal) else None
    dev = {k: v[v.index <= dev_end] for k, v in datasets.items()}
    dev_cal = cal[:cut]
    log(
        f"development {dev_cal[0].date()}→{dev_end.date()} ({len(dev_cal)} bars); "
        f"hold-out {'none' if not holdout else f'{holdout[0].date()}→{holdout[1].date()}'}"
    )

    folds = walk_forward_folds(
        dev_cal,
        int(cfg.train_years * TRADING_DAYS),
        int(cfg.test_years * TRADING_DAYS),
        embargo=cfg.embargo_days,
        anchored=cfg.anchored,
    )
    if not folds:
        raise OmegaError("Development period too short for the walk-forward settings")
    log(f"{len(folds)} walk-forward folds (train {cfg.train_years}y, test {cfg.test_years}y)")

    base = BacktestConfig(
        strategy_id="cash",
        initial_capital=cfg.initial_capital,
        costs=cfg.costs,
        execution=cfg.execution,
        cash_rate_annual=cfg.cash_rate_annual,
        risk=RiskLimits(max_position_weight=cfg.max_position_weight),
    )
    oos_windows = [(f.test_start, f.test_end) for f in folds]

    def _bench(sid: str) -> pd.Series:
        rets = []
        for s, e in oos_windows:
            hist = {k: v[v.index <= e] for k, v in dev.items()}
            r = run_portfolio_backtest(
                hist,
                base.model_copy(update={"strategy_id": sid, "start": s.date(), "end": e.date()}),
            )
            if r.halted:
                # A truncated benchmark would silently corrupt every comparison.
                raise OmegaError(
                    f"Benchmark '{sid}' halted in window {s.date()}→{e.date()}: {r.halt_diagnostic}"
                )
            rets.append(r.returns)
        out = pd.concat(rets).sort_index()
        return out[~out.index.duplicated()]

    oos: dict[str, pd.Series] = {"cash": _bench("cash"), "buy_and_hold": _bench("buy_and_hold")}
    summary_rows, all_trial_sharpes, strat_out = [], [], {}
    for st in cfg.strategies:
        log(f"training {st.id}: grid {st.grid or '{}'} × {len(folds)} folds")
        sbase = base.model_copy(update={"strategy_id": st.id, "strategy_params": st.params})
        tr = walk_forward_train(dev, sbase, st.grid, folds, objective=cfg.objective)
        tr.folds.to_csv(out_dir / f"folds_{st.id}.csv", index=False)
        tr.trials.to_csv(out_dir / f"trials_{st.id}.csv", index=False)
        oos[st.id] = tr.oos_returns
        # each training trial's score is a (train) Sharpe; use them for DSR breadth
        if cfg.objective == "sharpe":
            all_trial_sharpes += [
                s / math.sqrt(TRADING_DAYS) for s in tr.trials["train_score"] if math.isfinite(s)
            ]
        strat_out[st.id] = {"n_trials": tr.n_trials, "param_stability": tr.param_stability}
        log(f"training {st.id}: done ({tr.n_trials} trials)")
        n_bad = int((tr.folds["status"] != "ok").sum()) if not tr.folds.empty else 0
        if n_bad:
            errs = tr.trials.loc[tr.trials["error"].astype(bool), "error"]
            first = errs.iloc[0] if not errs.empty else "n/a"
            log(f"WARNING {st.id}: {n_bad}/{len(tr.folds)} folds not ok; first error: {first}")

    eq = pd.DataFrame({k: (1 + v).cumprod() for k, v in oos.items()}).ffill()
    eq.round(6).to_csv(out_dir / "oos_equity_normalised.csv")
    for k, r in oos.items():
        if r.empty:
            continue
        e = (1 + r).cumprod() * cfg.initial_capital
        e = pd.concat(
            [pd.Series([cfg.initial_capital], index=[r.index[0] - pd.Timedelta(days=1)]), e]
        )
        m = compute_metrics(e).values
        psr = probabilistic_sharpe_ratio(r)
        row = {
            "strategy": k,
            **{
                x: _clean(m.get(x))
                for x in (
                    "total_return",
                    "cagr",
                    "annual_volatility",
                    "sharpe",
                    "sortino",
                    "max_drawdown",
                    "calmar",
                )
            },
            "psr_0": psr.psr,
        }
        if k not in ("cash", "buy_and_hold"):
            trials = all_trial_sharpes or ([psr.sharpe] if psr.sharpe else [])
            row["dsr"] = deflated_sharpe_ratio(r, trials).psr
            row["n_trials_study"] = len(trials)
        summary_rows.append(row)
    summary = pd.DataFrame(summary_rows)
    summary.to_csv(out_dir / "oos_summary.csv", index=False)
    log("out-of-sample summary:\n" + summary.round(4).to_string(index=False))

    holdout_result = None
    if evaluate_holdout and holdout:
        holdout_result = _evaluate_holdout(
            cfg, datasets, dev, base, holdout, paths, log, force_holdout, out_dir
        )

    meta = {
        "run_id": run_id,
        "study": cfg.model_dump(mode="json"),
        "study_fingerprint": cfg.fingerprint(),
        "disclaimer": SIMULATION_DISCLAIMER,
        "created_at": datetime.now(UTC).isoformat(),
        "tickers_used": tickers,
        "development": [str(dev_cal[0].date()), str(dev_end.date())],
        "holdout": [str(holdout[0].date()), str(holdout[1].date())] if holdout else None,
        "holdout_evaluated": holdout_result is not None,
        "holdout_result": holdout_result,
        "n_folds": len(folds),
        "strategies": strat_out,
        "oos_summary": summary.to_dict(orient="records"),
        "environment": {
            "omega": __version__,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
    }
    (out_dir / "data_manifest.json").write_text(
        json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
    )
    (out_dir / "study_summary.json").write_text(
        json.dumps(meta, indent=2, default=_json_default), encoding="utf-8"
    )
    (out_dir / "log.txt").write_text("\n".join(log.lines), encoding="utf-8")
    (out_dir / "README.txt").write_text(
        "Trading System Omega study export — derived results only (no raw prices).\n"
        f"{SIMULATION_DISCLAIMER}\nSend this zip back for analysis: omega ingest-study <zip>\n",
        encoding="utf-8",
    )
    zip_path = None
    if export:
        zip_path = shutil.make_archive(str(out_dir), "zip", root_dir=out_dir)
        log(f"export ready: {zip_path}")
    meta["export_zip"] = zip_path
    meta["export_dir"] = str(out_dir)
    return meta


def _evaluate_holdout(cfg, datasets, dev, base, holdout, paths, log, force, out_dir):
    log_path = paths.root / "experiments" / "holdout_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    fp = cfg.fingerprint()
    previous = []
    if log_path.exists():
        previous = [json.loads(x) for x in log_path.read_text("utf-8").splitlines() if x.strip()]
    used = [p for p in previous if p["study_fingerprint"] == fp]
    if used and not force:
        log(
            "HOLD-OUT already evaluated for this exact study config — refused "
            "(use force only if you accept it is no longer independent)"
        )
        return {"status": "refused: already used", "previous": used}
    rows = []
    for st in cfg.strategies:
        sbase = base.model_copy(update={"strategy_id": st.id, "strategy_params": st.params})
        params, score = select_final_params(dev, sbase, st.grid, objective=cfg.objective)
        cfgh = sbase.model_copy(
            update={
                "strategy_params": {**st.params, **params},
                "start": holdout[0].date(),
                "end": holdout[1].date(),
            }
        )
        res = run_portfolio_backtest(datasets, cfgh)
        m = compute_metrics(res.equity_curve, round_trips=res.round_trips, fills=res.fills).values
        rows.append(
            {
                "strategy": st.id,
                "params": params,
                "dev_score": score,
                **{
                    k: _clean(m.get(k))
                    for k in ("total_return", "sharpe", "max_drawdown", "n_trades")
                },
            }
        )
    bh = run_portfolio_backtest(
        datasets,
        base.model_copy(
            update={
                "strategy_id": "buy_and_hold",
                "start": holdout[0].date(),
                "end": holdout[1].date(),
            }
        ),
    )
    bm = compute_metrics(bh.equity_curve).values
    rows.append(
        {
            "strategy": "buy_and_hold",
            **{k: _clean(bm.get(k)) for k in ("total_return", "sharpe", "max_drawdown")},
        }
    )
    pd.DataFrame(rows).to_csv(out_dir / "holdout_results.csv", index=False)
    entry = {
        "study_fingerprint": fp,
        "at": datetime.now(UTC).isoformat(),
        "forced_reuse": bool(used),
        "results": rows,
    }
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=_json_default) + "\n")
    log("HOLD-OUT evaluated" + (" (REUSED — not independent)" if used else " (first use)"))
    return {"status": "evaluated", "independent": not used, "results": rows}


def ingest_study(zip_path: str | Path, paths: ProjectPaths | None = None) -> dict[str, Any]:
    """Unpack a study export (e.g. sent back from another machine) for analysis."""
    paths = paths or ProjectPaths.default()
    zip_path = Path(zip_path)
    dest = paths.root / "experiments" / "imports" / zip_path.stem
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            target = (dest / member).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise OmegaError(f"Unsafe path in archive: {member}")
        zf.extractall(dest)
    summary = json.loads((dest / "study_summary.json").read_text("utf-8"))
    summary["imported_to"] = str(dest)
    return summary
