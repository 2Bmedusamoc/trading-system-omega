"""Daily backtesting engine.

Timeline for bar t (one trading session)::

    OPEN_t   : execute the order decided at CLOSE_{t-1} at open_t +/- hypothetical
               half-spread and slippage, plus simulated commission.
    CLOSE_t  : mark-to-market, risk monitoring, then the strategy's target weight
               for t (computed from data <= t) is reviewed by the risk engine and
               converted into an order for OPEN_{t+1}.

A decision taken on the last bar has no next open and expires unfilled.
Liquidity cap uses the PREVIOUS bar's volume (known at decision time).

Strategy weights are computed once on the full history for speed. This is safe
only because every strategy is causal, which is enforced by the generic
truncation test in tests/unit/test_no_lookahead.py for every registered strategy.
"""

from __future__ import annotations

import math
import platform
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from trading_system import SIMULATION_DISCLAIMER, __version__
from trading_system.config.settings import BacktestConfig
from trading_system.core.errors import CircuitBreakerTripped, OmegaError
from trading_system.core.schema import DatasetMetadata
from trading_system.data.fingerprint import fingerprint_frame
from trading_system.portfolio.portfolio import Fill, VirtualPortfolio
from trading_system.risk.engine import RiskEngine
from trading_system.strategies import create_strategy
from trading_system.validation.checks import validate_ohlcv


@dataclass
class BacktestResult:
    config: BacktestConfig
    strategy: dict[str, Any]
    equity: pd.DataFrame  # per-bar state at close
    fills: pd.DataFrame
    round_trips: pd.DataFrame
    risk_events: pd.DataFrame
    halted: bool
    halt_diagnostic: dict[str, Any] | None
    provenance: dict[str, Any]
    warnings: list[str] = field(default_factory=list)

    @property
    def equity_curve(self) -> pd.Series:
        return self.equity["equity"]

    @property
    def returns(self) -> pd.Series:
        return self.equity_curve.pct_change(fill_method=None).dropna()


def _software_version() -> dict[str, str]:
    commit = "unknown"
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=Path(__file__).resolve().parent,
        )
        if out.returncode == 0:
            commit = out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return {
        "package_version": __version__,
        "git_commit": commit,
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }


def _round_trips(fills: pd.DataFrame, instrument: str) -> pd.DataFrame:
    """Flat-to-flat position episodes with net P&L (costs included)."""
    cols = ["entry_time", "exit_time", "buy_notional", "sell_notional", "costs", "pnl", "return"]
    if fills.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    qty = 0.0
    cur: dict[str, Any] | None = None
    for f in fills[fills["instrument"] == instrument].itertuples():
        if cur is None:
            cur = {"entry_time": f.timestamp, "buy": 0.0, "sell": 0.0, "costs": 0.0}
        cur["costs"] += f.commission + f.impact_cost
        if f.side == "buy":
            qty += f.quantity
            cur["buy"] += f.notional + f.commission
        else:
            qty -= f.quantity
            cur["sell"] += f.notional - f.commission
        if abs(qty) < 1e-9:
            pnl = cur["sell"] - cur["buy"]
            rows.append(
                {
                    "entry_time": cur["entry_time"],
                    "exit_time": f.timestamp,
                    "buy_notional": cur["buy"],
                    "sell_notional": cur["sell"],
                    "costs": cur["costs"],
                    "pnl": pnl,
                    "return": pnl / cur["buy"] if cur["buy"] else np.nan,
                }
            )
            cur, qty = None, 0.0
    return pd.DataFrame(rows, columns=cols)


def run_backtest(
    data: pd.DataFrame,
    config: BacktestConfig,
    *,
    instrument: str = "ASSET",
    dataset_meta: DatasetMetadata | None = None,
    risk_engine: RiskEngine | None = None,
) -> BacktestResult:
    """Simulate ``config.strategy_id`` on a single-instrument daily OHLCV frame."""
    if data.empty:
        raise OmegaError("Cannot backtest an empty dataset")
    report = validate_ohlcv(data, adjustment=dataset_meta.adjustment if dataset_meta else "unknown")
    if not report.is_valid and config.risk.halt_on_invalid_data:
        report.raise_if_invalid()

    strategy = create_strategy(config.strategy_id, **config.strategy_params)
    # Causal weights over full history; history before ``start`` serves as warm-up.
    weights_full = strategy.target_weights(data)

    sim = data
    if config.start:
        sim = sim[sim.index >= pd.Timestamp(config.start)]
    if config.end:
        sim = sim[sim.index <= pd.Timestamp(config.end)]
    if len(sim) < 2:
        raise OmegaError("Simulation window must contain at least 2 bars")
    weights = weights_full.reindex(sim.index)

    costs, ex = config.costs, config.execution
    impact = costs.one_way_price_impact_bps / 1e4
    comm_rate = costs.commission_bps / 1e4
    pf = VirtualPortfolio(config.initial_capital)
    risk = risk_engine or RiskEngine(config.risk)
    risk.peak_equity = config.initial_capital

    n = len(sim)
    rec = {
        k: np.full(n, np.nan)
        for k in (
            "cash",
            "position_qty",
            "position_value",
            "equity",
            "weight",
            "target_weight",
            "approved_weight",
        )
    }
    pending: dict[str, Any] | None = None
    halted, halt_diag = False, None
    warnings: list[str] = []
    last_t = -1

    idx = sim.index
    o = sim["open"].to_numpy(float)
    c = sim["close"].to_numpy(float)
    try:
        for t in range(n):
            ts = idx[t]
            bar = sim.iloc[t]
            bar_ok = risk.check_bar(ts, bar)

            # ---------------- OPEN: execute pending order
            if pending is not None:
                qty = pending["quantity"]
                side = "buy" if qty > 0 else "sell"
                q = abs(qty)
                if not bar_ok:
                    warnings.append(f"{ts.date()}: order not filled (invalid bar)")
                    q = 0.0
                vol_cap = ex.max_participation_of_volume
                if q > 0 and vol_cap is not None:
                    pv = pending["prev_volume"]
                    max_q = vol_cap * pv if (pv is not None and math.isfinite(pv)) else 0.0
                    if not ex.allow_fractional_shares:
                        max_q = math.floor(max_q)
                    if q > max_q:
                        warnings.append(
                            f"{ts.date()}: fill capped by liquidity {q:.2f}->{max_q:.2f}"
                        )
                        q = max_q
                if q > 0:
                    ref = o[t]
                    price = ref * (1 + impact) if side == "buy" else ref * (1 - impact)
                    if side == "buy":
                        q = risk.cap_buy_quantity(
                            ts,
                            q,
                            price,
                            comm_rate,
                            costs.min_commission,
                            pf.cash,
                            ex.allow_fractional_shares,
                        )
                    else:
                        q = min(q, pf.quantity(instrument))
                    if q > 0:
                        commission = max(costs.min_commission, q * price * comm_rate)
                        pf.apply_fill(
                            Fill(
                                ts,
                                instrument,
                                side,
                                q,
                                ref,
                                price,
                                commission,
                                pending["decision_ts"],
                            )
                        )
                pending = None

            # ---------------- CLOSE: mark-to-market and monitor
            px = c[t] if bar_ok else (c[last_t] if last_t >= 0 else o[t])
            prices = {instrument: px}
            equity = pf.equity(prices)
            risk.monitor(ts, equity=equity, cash=pf.cash, positions=pf.positions, prices=prices)
            qty_held = pf.quantity(instrument)
            rec["cash"][t] = pf.cash
            rec["position_qty"][t] = qty_held
            rec["position_value"][t] = qty_held * px
            rec["equity"][t] = equity
            rec["weight"][t] = qty_held * px / equity if equity > 0 else 0.0
            last_t = t

            # ---------------- CLOSE: decision for next open
            requested = float(weights.iloc[t])
            rec["target_weight"][t] = requested
            if t == n - 1 or not bar_ok:
                continue  # no next open in window / unusable bar
            decision = risk.review_target(ts, instrument, requested)
            w = decision.approved_weight
            rec["approved_weight"][t] = w
            current_w = rec["weight"][t]
            if abs(w - current_w) < ex.rebalance_threshold and not (w == 0 and qty_held > 0):
                continue
            target_qty = w * equity / c[t]
            if not ex.allow_fractional_shares:
                target_qty = math.floor(target_qty + 1e-9)
            delta = target_qty - qty_held
            if abs(delta) < 1e-9:
                continue
            if risk.allow_order(ts, instrument):
                pending = {
                    "quantity": delta,
                    "decision_ts": ts,
                    "prev_volume": float(sim["volume"].iloc[t]),
                }
    except CircuitBreakerTripped as exc:
        halted, halt_diag = True, {"reason": exc.reason, **exc.diagnostic}

    equity_df = pd.DataFrame(rec, index=idx)
    if halted:
        equity_df = equity_df.iloc[: last_t + 1]
    fills_df = pd.DataFrame([f.as_dict() for f in pf.fills])
    if fills_df.empty:
        fills_df = pd.DataFrame(
            columns=[
                "timestamp",
                "instrument",
                "side",
                "quantity",
                "reference_price",
                "fill_price",
                "commission",
                "decision_timestamp",
                "notional",
                "impact_cost",
            ]
        )

    provenance = {
        "disclaimer": SIMULATION_DISCLAIMER,
        "run_at": datetime.now(UTC).isoformat(),
        "dataset_id": dataset_meta.dataset_id if dataset_meta else None,
        "dataset_fingerprint": dataset_meta.fingerprint
        if dataset_meta
        else fingerprint_frame(data),
        "instrument": instrument,
        "sim_start": str(idx[0].date()),
        "sim_end": str(idx[-1].date()),
        "n_bars": int(len(equity_df)),
        "data_validation_status": report.status,
        "execution_assumptions": config.execution.model_dump(),
        "cost_assumptions": config.costs.model_dump(),
        "cost_note": "All costs are hypothetical simulation parameters, not observed data.",
        "software": _software_version(),
        "random_seed": config.random_seed,
        "total_commission": pf.total_commission,
        "total_impact_cost": pf.total_impact_cost,
    }
    return BacktestResult(
        config=config,
        strategy=strategy.describe(),
        equity=equity_df,
        fills=fills_df,
        round_trips=_round_trips(fills_df, instrument),
        risk_events=risk.to_frame(),
        halted=halted,
        halt_diagnostic=halt_diag,
        provenance=provenance,
        warnings=warnings,
    )


def run_with_benchmarks(
    data: pd.DataFrame,
    config: BacktestConfig,
    *,
    instrument: str = "ASSET",
    dataset_meta: DatasetMetadata | None = None,
) -> dict[str, BacktestResult]:
    """Run the strategy and each benchmark with identical dates, costs and execution."""
    out = {
        config.strategy_id: run_backtest(
            data, config, instrument=instrument, dataset_meta=dataset_meta
        )
    }
    for b in config.benchmarks:
        if b == config.strategy_id:
            continue
        bcfg = config.model_copy(update={"strategy_id": b, "strategy_params": {}})
        out[b] = run_backtest(data, bcfg, instrument=instrument, dataset_meta=dataset_meta)
    return out
