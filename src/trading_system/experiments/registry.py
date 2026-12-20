"""Append-only experiment registry.

Every run is stored, including negative and halted results. Records are never
overwritten or deleted by the software (rule: keep negative results).

Layout::

    experiments/results/registry.jsonl          one JSON line per experiment (index)
    experiments/results/<EXP-ID>/record.json    full record
    experiments/results/<EXP-ID>/equity.parquet strategy + benchmark equity curves
    experiments/results/<EXP-ID>/fills.parquet  simulated fills of the strategy
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import BaseModel, Field

from trading_system.analytics.metrics import MetricReport, compute_metrics
from trading_system.analytics.significance import (
    deflated_sharpe_ratio,
    probabilistic_sharpe_ratio,
)
from trading_system.backtesting.engine import BacktestResult


class ExperimentRecord(BaseModel):
    experiment_id: str
    created_at: datetime
    strategy_id: str
    strategy_name: str
    hypothesis: str
    dataset_id: str | None
    dataset_fingerprint: str | None
    config: dict[str, Any]
    sim_start: str
    sim_end: str
    metrics: dict[str, Any]
    metric_notes: dict[str, str] = Field(default_factory=dict)
    benchmark_metrics: dict[str, dict[str, Any]] = Field(default_factory=dict)
    halted: bool = False
    halt_diagnostic: dict[str, Any] | None = None
    n_risk_events: int = 0
    provenance: dict[str, Any] = Field(default_factory=dict)
    status: str = "completed"  # completed | halted
    conclusion: str = "Not yet reviewed."
    limitations: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    disclaimer: str = "Simulation result on historical/synthetic data. Not investment advice."


def _metrics_for(res: BacktestResult) -> MetricReport:
    return compute_metrics(
        res.equity_curve, round_trips=res.round_trips, fills=res.fills, weights=res.equity["weight"]
    )


class ExperimentRegistry:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "registry.jsonl"

    @staticmethod
    def _new_id(config: dict[str, Any], fingerprint: str | None) -> str:
        now = datetime.now(UTC)
        h = hashlib.sha256(
            (
                json.dumps(config, sort_keys=True, default=str) + str(fingerprint) + now.isoformat()
            ).encode()
        ).hexdigest()[:6]
        return f"EXP-{now:%Y%m%d-%H%M%S}-{h}"

    def record(
        self,
        results: dict[str, BacktestResult],
        *,
        strategy_key: str | None = None,
        conclusion: str = "Not yet reviewed.",
        limitations: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> ExperimentRecord:
        key = strategy_key or next(iter(results))
        main = results[key]
        cfg = main.config.model_dump(mode="json")
        m = _metrics_for(main)
        self._add_significance(m, main)
        bench = {k: _metrics_for(r).values for k, r in results.items() if k != key}
        exp_id = self._new_id(cfg, main.provenance.get("dataset_fingerprint"))
        rec = ExperimentRecord(
            experiment_id=exp_id,
            created_at=datetime.now(UTC),
            strategy_id=main.config.strategy_id,
            strategy_name=main.strategy.get("name", main.config.strategy_id),
            hypothesis=main.config.hypothesis or main.strategy.get("hypothesis", ""),
            dataset_id=main.provenance.get("dataset_id"),
            dataset_fingerprint=main.provenance.get("dataset_fingerprint"),
            config=cfg,
            sim_start=main.provenance["sim_start"],
            sim_end=main.provenance["sim_end"],
            metrics=m.values,
            metric_notes=m.notes,
            benchmark_metrics=bench,
            halted=main.halted,
            halt_diagnostic=main.halt_diagnostic,
            n_risk_events=len(main.risk_events),
            provenance=main.provenance,
            status="halted" if main.halted else "completed",
            conclusion=conclusion,
            limitations=(limitations or []) + list(main.strategy.get("limitations", [])),
            tags=tags or [],
        )
        d = self.root / exp_id
        d.mkdir(parents=True, exist_ok=False)
        (d / "record.json").write_text(rec.model_dump_json(indent=2), encoding="utf-8")
        eq = pd.DataFrame({k: r.equity_curve for k, r in results.items()})
        eq.to_parquet(d / "equity.parquet")
        main.equity.to_parquet(d / "state.parquet")
        if not main.fills.empty:
            main.fills.to_parquet(d / "fills.parquet")
        with self.index.open("a", encoding="utf-8") as fh:
            fh.write(rec.model_dump_json() + "\n")
        return rec

    def _add_significance(self, m: MetricReport, main: BacktestResult) -> None:
        """PSR vs 0 and DSR over every recorded trial on the same dataset fingerprint.

        Each recorded experiment counts as one trial (benchmarks excluded), so the
        deflation grows as more variants are tried — the registry makes the number of
        trials explicit instead of hiding it.
        """
        fp = main.provenance.get("dataset_fingerprint")
        r = main.returns
        prior = [
            rec.metrics["sharpe"] / math.sqrt(252)
            for rec in self.list()
            if rec.dataset_fingerprint == fp and rec.metrics.get("sharpe") is not None
        ]
        psr = probabilistic_sharpe_ratio(r)
        current = psr.sharpe
        trials = prior + ([current] if current is not None else [])
        dsr = deflated_sharpe_ratio(r, trials)
        m.values["psr_0"] = psr.psr
        m.values["dsr"] = dsr.psr
        m.values["n_trials_same_dataset"] = len(trials)
        if psr.note:
            m.notes["psr_0"] = psr.note
        m.notes["dsr"] = dsr.note

    def list(self) -> list[ExperimentRecord]:
        if not self.index.exists():
            return []
        latest: dict[str, ExperimentRecord] = {}
        for line in self.index.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = ExperimentRecord.model_validate_json(line)
                latest[rec.experiment_id] = rec  # later lines supersede (conclusion updates)
        return list(latest.values())

    def get(self, experiment_id: str) -> ExperimentRecord:
        p = self.root / experiment_id / "record.json"
        return ExperimentRecord.model_validate_json(p.read_text(encoding="utf-8"))

    def equity(self, experiment_id: str) -> pd.DataFrame:
        return pd.read_parquet(self.root / experiment_id / "equity.parquet")

    def to_frame(self) -> pd.DataFrame:
        rows = []
        for r in self.list():
            rows.append(
                {
                    "experiment_id": r.experiment_id,
                    "created_at": r.created_at,
                    "strategy": r.strategy_id,
                    "dataset": r.dataset_id,
                    "period": f"{r.sim_start} → {r.sim_end}",
                    "status": r.status,
                    "total_return": r.metrics.get("total_return"),
                    "sharpe": r.metrics.get("sharpe"),
                    "max_drawdown": r.metrics.get("max_drawdown"),
                    "n_trades": r.metrics.get("n_trades"),
                    "bh_total_return": r.benchmark_metrics.get("buy_and_hold", {}).get(
                        "total_return"
                    ),
                    "conclusion": r.conclusion,
                }
            )
        return pd.DataFrame(rows)

    def update_conclusion(self, experiment_id: str, conclusion: str) -> ExperimentRecord:
        """Conclusions may be added after review; metrics/config are never edited."""
        rec = self.get(experiment_id).model_copy(update={"conclusion": conclusion})
        (self.root / experiment_id / "record.json").write_text(
            rec.model_dump_json(indent=2), encoding="utf-8"
        )
        # The JSONL index is append-only: append a superseding line.
        with self.index.open("a", encoding="utf-8") as fh:
            fh.write(rec.model_dump_json() + "\n")
        return rec
