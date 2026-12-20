import streamlit as st

from trading_system.strategies import list_strategies
from trading_system.ui.common import banner, registry, store

banner()
st.title("Trading System Ω — Overview")
st.caption("Quantitative research & historical simulation platform. All portfolios are virtual.")

ds = store().list()
exps = registry().to_frame()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Datasets", len(ds))
c2.metric("Strategies (excl. benchmarks)", len(list_strategies(include_benchmarks=False)))
c3.metric("Recorded experiments", len(exps))
c4.metric("Execution mode", "Simulation")

if not ds:
    st.info("No dataset yet. Go to **Data** to generate the synthetic sample or import a CSV.")

st.subheader("Latest simulations")
if exps.empty:
    st.write("No experiment recorded yet — run one from **Backtest**.")
else:
    st.dataframe(
        exps.sort_values("created_at", ascending=False).head(10), hide_index=True, width="stretch"
    )

st.subheader("Component status")
st.dataframe(
    {
        "Component": [
            "Data (CSV, synthetic, Parquet, DuckDB)",
            "Validation",
            "Indicators/Features",
            "Strategies (STRAT-001, STRAT-002)",
            "Backtester (close→next open)",
            "Risk engine",
            "Analytics",
            "Experiments + walk-forward",
            "Reports",
            "ML / regimes / stat-arb",
        ],
        "Status": [
            "TESTED",
            "TESTED",
            "TESTED",
            "TESTED",
            "TESTED",
            "TESTED",
            "TESTED",
            "TESTED",
            "IMPLEMENTED",
            "PLANNED",
        ],
    },
    hide_index=True,
    width="stretch",
)
