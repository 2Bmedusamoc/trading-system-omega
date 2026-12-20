from typing import Any

import streamlit as st
from pydantic import ValidationError

from trading_system.backtesting.engine import run_with_benchmarks
from trading_system.config.settings import BacktestConfig, CostModel, ExecutionModel, RiskLimits
from trading_system.core.errors import OmegaError
from trading_system.reporting.html_report import write_html_report
from trading_system.strategies import STRATEGY_REGISTRY, list_strategies
from trading_system.ui.common import banner, paths, registry, store

banner()
st.title("Backtest")
s = store()
metas = s.list()
if not metas:
    st.warning("No dataset available. Create one on the **Data** page first.")
    st.stop()

c1, c2 = st.columns(2)
ds_id = c1.selectbox("Dataset", [m.dataset_id for m in metas])
strategies = [c.spec.strategy_id for c in list_strategies(include_benchmarks=False)]
sid = c2.selectbox("Strategy", strategies, format_func=lambda x: STRATEGY_REGISTRY[x].spec.name)
meta = s.metadata(ds_id)

st.subheader("Parameters (illustrative defaults)")
props = STRATEGY_REGISTRY[sid].Params.model_json_schema().get("properties", {})
params: dict[str, Any] = {}
cols = st.columns(3)
for i, (name, spec) in enumerate(props.items()):
    col = cols[i % 3]
    default = spec.get("default")
    types = {spec.get("type")} | {a.get("type") for a in spec.get("anyOf", [])}
    if "boolean" in types:
        params[name] = col.checkbox(name, value=bool(default), help=spec.get("description"))
    elif "integer" in types:
        enabled = default is not None or "null" not in types
        if "null" in types:
            enabled = col.checkbox(f"use {name}", value=default is not None)
        if enabled:
            params[name] = int(
                col.number_input(
                    name, value=int(default or 20), step=1, help=spec.get("description")
                )
            )
        else:
            params[name] = None
    elif "number" in types:
        if "null" in types:
            enabled = col.checkbox(f"use {name}", value=default is not None)
            params[name] = (
                float(
                    col.number_input(
                        name, value=float(default or 0.15), help=spec.get("description")
                    )
                )
                if enabled
                else None
            )
        else:
            params[name] = float(
                col.number_input(name, value=float(default), help=spec.get("description"))
            )

st.subheader("Period, capital and hypothetical costs")
c1, c2, c3 = st.columns(3)
start = c1.date_input(
    "Start", value=meta.start.date(), min_value=meta.start.date(), max_value=meta.end.date()
)
end = c2.date_input(
    "End", value=meta.end.date(), min_value=meta.start.date(), max_value=meta.end.date()
)
capital = c3.number_input("Initial virtual capital", value=100_000.0, min_value=100.0, step=1000.0)
c1, c2, c3, c4 = st.columns(4)
comm = c1.number_input("Commission (bps)", value=5.0, min_value=0.0)
spread = c2.number_input("Spread (bps, full)", value=5.0, min_value=0.0)
slip = c3.number_input("Slippage (bps)", value=5.0, min_value=0.0)
frac = c4.checkbox("Fractional shares", value=False)
c1, c2, c3 = st.columns(3)
max_w = c1.slider("Max position weight (risk)", 0.1, 1.0, 1.0, 0.05)
dd_halt = c2.slider("Halt if drawdown exceeds", 0.1, 0.95, 0.6, 0.05)
part = c3.slider("Max participation of volume", 0.01, 1.0, 0.10, 0.01)
notes = st.text_input("Notes / hypothesis for this run", "")

if st.button("Run simulation", type="primary"):
    try:
        cfg = BacktestConfig(
            strategy_id=sid,
            strategy_params=params,
            dataset_id=ds_id,
            start=start,
            end=end,
            initial_capital=capital,
            costs=CostModel(commission_bps=comm, spread_bps=spread, slippage_bps=slip),
            execution=ExecutionModel(
                allow_fractional_shares=frac, max_participation_of_volume=part
            ),
            risk=RiskLimits(
                max_position_weight=max_w, max_gross_exposure=1.0, max_drawdown_halt=dd_halt
            ),
            benchmarks=("cash", "buy_and_hold", "simple_momentum"),
            notes=notes,
        )
        with st.spinner("Simulating…"):
            data = s.load(ds_id)
            results = run_with_benchmarks(data, cfg, instrument=meta.instrument, dataset_meta=meta)
            rec = registry().record(results, strategy_key=sid)
            report = write_html_report(
                results,
                paths().reports / f"{rec.experiment_id}.html",
                experiment_id=rec.experiment_id,
            )
        st.session_state["last_results"] = results
        st.session_state["last_experiment"] = rec.experiment_id
        if results[sid].halted:
            st.error(f"Simulation halted by the risk engine: {results[sid].halt_diagnostic}")
        st.success(f"Recorded {rec.experiment_id}. Report: {report}")
        st.info("Open the **Performance** page to inspect the results.")
    except (ValidationError, OmegaError, ValueError) as exc:
        st.error(f"Configuration or simulation error: {exc}")
