"""Trading System Ω — local research dashboard.

    uv run streamlit run app.py

SIMULATION ONLY — NO REAL FINANCIAL TRANSACTIONS.
"""

from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Trading System Ω (simulation)", page_icon="Ω", layout="wide")

VIEWS = Path(__file__).parent / "src" / "trading_system" / "ui" / "views"

pages = [
    st.Page(VIEWS / "overview.py", title="Overview", icon="🏠", default=True),
    st.Page(VIEWS / "data.py", title="Data", icon="🗄️"),
    st.Page(VIEWS / "strategies.py", title="Strategies", icon="🧭"),
    st.Page(VIEWS / "backtest.py", title="Backtest", icon="⚙️"),
    st.Page(VIEWS / "performance.py", title="Performance", icon="📈"),
    st.Page(VIEWS / "experiments.py", title="Experiments", icon="🧪"),
    st.Page(VIEWS / "health.py", title="System health", icon="🩺"),
]
st.navigation(pages).run()
