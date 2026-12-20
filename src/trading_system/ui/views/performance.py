import streamlit as st

from trading_system.analytics.metrics import compute_metrics, metrics_table
from trading_system.reporting.charts import drawdown_figure, equity_figure, price_figure
from trading_system.ui.common import banner, format_metrics_frame, registry, store

banner()
st.title("Performance")
st.caption(
    "Simulated, net of hypothetical costs. Past simulated performance says nothing "
    "about future results."
)

results = st.session_state.get("last_results")
if results:
    key = next(iter(results))
    main = results[key]
    st.write(f"Last run: **{st.session_state.get('last_experiment')}** — {main.strategy['name']}")
    if main.halted:
        st.error(f"Halted: {main.halt_diagnostic}")
    reps = {
        k: compute_metrics(
            r.equity_curve, round_trips=r.round_trips, fills=r.fills, weights=r.equity["weight"]
        )
        for k, r in results.items()
    }
    m = reps[key].values
    c = st.columns(5)
    from trading_system.ui.common import fmt_metric

    for col, name in zip(
        c, ["total_return", "cagr", "sharpe", "max_drawdown", "n_trades"], strict=True
    ):
        col.metric(name, fmt_metric(name, m.get(name)))
    curves = {k: r.equity_curve for k, r in results.items()}
    st.plotly_chart(equity_figure(curves), width="stretch")
    st.plotly_chart(drawdown_figure(curves), width="stretch")
    st.subheader("Metrics vs benchmarks")
    st.dataframe(format_metrics_frame(metrics_table(reps)), width="stretch")
    if reps[key].notes:
        st.caption("Notes: " + "; ".join(f"{k}: {v}" for k, v in reps[key].notes.items()))
    t1, t2, t3, t4 = st.tabs(["Price & fills", "Simulated fills", "Round trips", "Risk events"])
    with t1:
        ds = main.provenance.get("dataset_id")
        if ds:
            data = store().load(ds).loc[main.equity.index[0] : main.equity.index[-1]]
            st.plotly_chart(price_figure(data, main.fills), width="stretch")
    with t2:
        st.dataframe(main.fills, width="stretch")
    with t3:
        st.dataframe(main.round_trips, width="stretch")
    with t4:
        st.dataframe(main.risk_events, width="stretch")
else:
    st.info("No simulation in this session. Showing a recorded experiment instead.")
    reg = registry()
    recs = reg.list()
    if not recs:
        st.write("No experiment recorded yet.")
        st.stop()
    exp_id = st.selectbox("Experiment", [r.experiment_id for r in reversed(recs)])
    rec = reg.get(exp_id)
    eq = reg.equity(exp_id)
    curves = {c: eq[c].dropna() for c in eq.columns}
    st.plotly_chart(equity_figure(curves), width="stretch")
    st.plotly_chart(drawdown_figure(curves), width="stretch")
    import pandas as pd

    mt = pd.DataFrame({rec.strategy_id: rec.metrics, **rec.benchmark_metrics})
    st.dataframe(format_metrics_frame(mt), width="stretch")
