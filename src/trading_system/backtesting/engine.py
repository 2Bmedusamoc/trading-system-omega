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

import hashlib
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
    weights: pd.DataFrame | None = None  # per-instrument actual weights at close
    quantities: pd.DataFrame | None = None  # per-instrument simulated quantities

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


def _combined_fingerprint(fps: dict[str, str]) -> str:
    if len(fps) == 1:
        return next(iter(fps.values()))
    h = hashlib.sha256()
    for k in sorted(fps):
        h.update(f"{k}:{fps[k]};".encode())
    return h.hexdigest()


def run_backtest(
    data: pd.DataFrame,
    config: BacktestConfig,
    *,
    instrument: str = "ASSET",
    dataset_meta: DatasetMetadata | None = None,
    risk_engine: RiskEngine | None = None,
) -> BacktestResult:
    """Simulate ``config.strategy_id`` on a single-instrument daily OHLCV frame."""
    return run_portfolio_backtest(
        {instrument: data},
        config,
        dataset_metas={instrument: dataset_meta} if dataset_meta else None,
        risk_engine=risk_engine,
    )


def run_portfolio_backtest(
    datasets: dict[str, pd.DataFrame],
    config: BacktestConfig,
    *,
    allocations: dict[str, float] | None = None,
    dataset_metas: dict[str, DatasetMetadata] | None = None,
    risk_engine: RiskEngine | None = None,
) -> BacktestResult:
    """Simulate one strategy applied independently to several instruments.

    Target weight of instrument i at close t = strategy_signal_i(t) x allocation_i
    (default allocation: 1/N). The risk engine then caps each position
    (``max_position_weight``, concentration) and scales the whole book down if the
    gross exposure would exceed ``max_gross_exposure`` / ``1 - min_cash_weight``.
    At each open, sells are executed before buys so that freed cash can be reused.
    Instruments trade on their own calendars: a missing bar means no fill and no
    decision for that instrument; its last close is carried forward for valuation.
    """
    if not datasets:
        raise OmegaError("No dataset given")
    metas = dataset_metas or {}
    insts = list(datasets)
    alloc = allocations or {i: 1.0 / len(insts) for i in insts}
    if set(alloc) != set(insts):
        raise OmegaError("allocations must cover exactly the given instruments")
    if any(a < 0 for a in alloc.values()) or sum(alloc.values()) > 1 + 1e-9:
        raise OmegaError("allocations must be >= 0 and sum to <= 1 (no leverage)")

    reports = {}
    strategy = create_strategy(config.strategy_id, **config.strategy_params)
    weights_full: dict[str, pd.Series] = {}
    for inst, df in datasets.items():
        if df.empty:
            raise OmegaError(f"Cannot backtest an empty dataset ({inst})")
        meta = metas.get(inst)
        rep = validate_ohlcv(df, adjustment=meta.adjustment if meta else "unknown")
        if not rep.is_valid and config.risk.halt_on_invalid_data:
            rep.raise_if_invalid()
        reports[inst] = rep
        # Causal weights over full history; history before ``start`` serves as warm-up.
        weights_full[inst] = strategy.target_weights(df)

    cal = pd.DatetimeIndex(
        sorted(set().union(*(df.index for df in datasets.values()))), name="timestamp"
    )
    if config.start:
        cal = cal[cal >= pd.Timestamp(config.start)]
    if config.end:
        cal = cal[cal <= pd.Timestamp(config.end)]
    if len(cal) < 2:
        raise OmegaError("Simulation window must contain at least 2 bars")
    n = len(cal)
    sims = {i: datasets[i].reindex(cal) for i in insts}
    has_bar = {i: sims[i]["close"].notna().to_numpy() for i in insts}
    o = {i: sims[i]["open"].to_numpy(float) for i in insts}
    c = {i: sims[i]["close"].to_numpy(float) for i in insts}
    vol = {i: sims[i]["volume"].to_numpy(float) for i in insts}
    w_sig = {i: weights_full[i].reindex(cal).to_numpy(float) for i in insts}
    valid = {}
    for i in insts:
        hi = sims[i]["high"].to_numpy(float)
        lo = sims[i]["low"].to_numpy(float)
        with np.errstate(invalid="ignore"):
            px = np.vstack([o[i], hi, lo, c[i]])
            valid[i] = (
                np.isfinite(px).all(axis=0)
                & (px > 0).all(axis=0)
                & (hi >= np.maximum.reduce([o[i], c[i], lo]))
                & (lo <= np.minimum.reduce([o[i], c[i], hi]))
                & np.isfinite(vol[i])
                & (vol[i] >= 0)
            )

    costs, ex = config.costs, config.execution
    impact = costs.one_way_price_impact_bps / 1e4
    comm_rate = costs.commission_bps / 1e4
    pf = VirtualPortfolio(config.initial_capital)
    risk = risk_engine or RiskEngine(config.risk)
    risk.peak_equity = config.initial_capital
    cash_rate_bar = (1.0 + config.cash_rate_annual) ** (1.0 / 252) - 1.0
    gross_cap = min(config.risk.max_gross_exposure, 1.0 - config.risk.min_cash_weight)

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
    per = {k: {i: np.full(n, np.nan) for i in insts} for k in ("qty", "weight", "approved")}
    pending: dict[str, dict[str, Any]] = {}
    last_px: dict[str, float] = {}
    halted, halt_diag = False, None
    warnings: list[str] = []
    last_t = -1

    try:
        for t in range(n):
            ts = cal[t]
            bar_ok = {}
            for i in insts:
                if not has_bar[i][t]:
                    bar_ok[i] = False
                elif valid[i][t]:
                    bar_ok[i] = True  # fast path; same rules as RiskEngine.check_bar
                else:
                    bar_ok[i] = risk.check_bar(ts, sims[i].iloc[t])  # halts or logs

            # ---------------- OPEN: execute pending orders (sells first, then buys)
            order_seq = sorted(pending.items(), key=lambda kv: kv[1]["quantity"] > 0)
            for i, order in order_seq:
                qty = order["quantity"]
                side = "buy" if qty > 0 else "sell"
                q = abs(qty)
                if not bar_ok[i]:
                    why = "no bar" if not has_bar[i][t] else "invalid bar"
                    warnings.append(f"{ts.date()} {i}: order not filled ({why})")
                    continue
                vol_cap = ex.max_participation_of_volume
                if vol_cap is not None:
                    pv = order["prev_volume"]
                    max_q = vol_cap * pv if (pv is not None and math.isfinite(pv)) else 0.0
                    if not ex.allow_fractional_shares:
                        max_q = math.floor(max_q)
                    if q > max_q:
                        warnings.append(
                            f"{ts.date()} {i}: fill capped by liquidity {q:.2f}->{max_q:.2f}"
                        )
                        q = max_q
                if q <= 0:
                    continue
                ref = o[i][t]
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
                    q = min(q, pf.quantity(i))
                if q > 0:
                    commission = max(costs.min_commission, q * price * comm_rate)
                    pf.apply_fill(
                        Fill(ts, i, side, q, ref, price, commission, order["decision_ts"])
                    )
            pending = {}

            # ---------------- CLOSE: interest on idle cash, mark-to-market, monitor
            if t > 0 and cash_rate_bar > 0:
                pf.accrue_interest(cash_rate_bar)
            for i in insts:
                if bar_ok[i]:
                    last_px[i] = c[i][t]
                elif i not in last_px and has_bar[i][t] and math.isfinite(o[i][t]):
                    last_px[i] = o[i][t]
            prices = {i: last_px[i] for i in insts if i in last_px}
            held = {i: q for i, q in pf.positions.items() if q}
            equity = pf.equity(prices)
            risk.monitor(ts, equity=equity, cash=pf.cash, positions=held, prices=prices)
            mv = 0.0
            for i in insts:
                q_i = pf.quantity(i)
                v_i = q_i * prices.get(i, 0.0)
                mv += v_i
                per["qty"][i][t] = q_i
                per["weight"][i][t] = v_i / equity if equity > 0 else 0.0
            rec["cash"][t] = pf.cash
            rec["position_qty"][t] = sum(pf.quantity(i) for i in insts)
            rec["position_value"][t] = mv
            rec["equity"][t] = equity
            rec["weight"][t] = mv / equity if equity > 0 else 0.0
            last_t = t

            # ---------------- CLOSE: decisions for next open
            requested = {
                i: (w_sig[i][t] if math.isfinite(w_sig[i][t]) else 0.0) * alloc[i]
                for i in insts
                if has_bar[i][t]
            }
            rec["target_weight"][t] = sum(requested.values()) if requested else np.nan
            if t == n - 1:
                continue
            approved = {}
            for i, w in requested.items():
                if not bar_ok[i]:
                    continue
                approved[i] = risk.review_target(ts, i, w).approved_weight
            # Instruments without a decision today keep their current weight in the book
            book = {i: per["weight"][i][t] for i in insts if i not in approved}
            approved = risk.scale_to_gross(ts, approved, fixed=book, cap=gross_cap)
            if approved:
                rec["approved_weight"][t] = sum(approved.values())
            for i, w in approved.items():
                per["approved"][i][t] = w
                qty_held = pf.quantity(i)
                current_w = per["weight"][i][t]
                if abs(w - current_w) < ex.rebalance_threshold and not (w == 0 and qty_held > 0):
                    continue
                target_qty = w * equity / c[i][t]
                if not ex.allow_fractional_shares:
                    target_qty = math.floor(target_qty + 1e-9)
                delta = target_qty - qty_held
                if abs(delta) < 1e-9:
                    continue
                if risk.allow_order(ts, i):
                    pending[i] = {
                        "quantity": delta,
                        "decision_ts": ts,
                        "prev_volume": float(vol[i][t]),
                    }
    except CircuitBreakerTripped as exc:
        halted, halt_diag = True, {"reason": exc.reason, **exc.diagnostic}

    equity_df = pd.DataFrame(rec, index=cal)
    weights_df = pd.DataFrame(per["weight"], index=cal)
    qty_df = pd.DataFrame(per["qty"], index=cal)
    if halted:
        equity_df = equity_df.iloc[: last_t + 1]
        weights_df = weights_df.iloc[: last_t + 1]
        qty_df = qty_df.iloc[: last_t + 1]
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
    rts = [_round_trips(fills_df, i).assign(instrument=i) for i in insts]
    round_trips = (
        pd.concat(rts, ignore_index=True) if len(rts) > 1 else rts[0].drop(columns="instrument")
    )

    fps = {
        i: (
            metas[i].fingerprint
            if metas.get(i) and metas[i].fingerprint
            else fingerprint_frame(datasets[i])
        )
        for i in insts
    }
    single = len(insts) == 1
    provenance = {
        "disclaimer": SIMULATION_DISCLAIMER,
        "run_at": datetime.now(UTC).isoformat(),
        "dataset_id": (
            metas[insts[0]].dataset_id
            if single and metas.get(insts[0])
            else ",".join(m.dataset_id for m in metas.values()) or None
        ),
        "dataset_fingerprint": _combined_fingerprint(fps),
        "instrument": insts[0] if single else ",".join(insts),
        "instruments": insts,
        "allocations": alloc,
        "sim_start": str(cal[0].date()),
        "sim_end": str(cal[-1].date()),
        "n_bars": int(len(equity_df)),
        "data_validation_status": (
            reports[insts[0]].status if single else {i: r.status for i, r in reports.items()}
        ),
        "execution_assumptions": config.execution.model_dump(),
        "cost_assumptions": config.costs.model_dump(),
        "cost_note": "All costs are hypothetical simulation parameters, not observed data.",
        "software": _software_version(),
        "random_seed": config.random_seed,
        "total_commission": pf.total_commission,
        "total_impact_cost": pf.total_impact_cost,
        "total_cash_interest": pf.total_interest,
        "cash_rate_annual": config.cash_rate_annual,
    }
    return BacktestResult(
        config=config,
        strategy=strategy.describe(),
        equity=equity_df,
        fills=fills_df,
        round_trips=round_trips,
        risk_events=risk.to_frame(),
        halted=halted,
        halt_diagnostic=halt_diag,
        provenance=provenance,
        warnings=warnings,
        weights=weights_df,
        quantities=qty_df,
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
