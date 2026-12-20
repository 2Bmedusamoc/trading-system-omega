"""Shared helpers for the Streamlit dashboard."""

from __future__ import annotations

import streamlit as st

from trading_system import SIMULATION_DISCLAIMER, __version__
from trading_system.config.paths import ProjectPaths
from trading_system.data.store import DatasetStore
from trading_system.experiments.registry import ExperimentRegistry

PCT_METRICS = {
    "total_return",
    "cagr",
    "annual_volatility",
    "max_drawdown",
    "win_rate",
    "time_in_market",
    "avg_exposure",
    "costs_pct_initial",
}


def paths() -> ProjectPaths:
    return ProjectPaths.default()


def store() -> DatasetStore:
    return DatasetStore(paths().data)


def registry() -> ExperimentRegistry:
    return ExperimentRegistry(paths().experiments)


def banner() -> None:
    """Persistent simulation-only warning, shown on every page."""
    st.markdown(
        f"""<div style="background:#7a1f1f;color:#fff;padding:8px 14px;border-radius:6px;
        font-weight:700;letter-spacing:.04em;margin-bottom:12px">⚠ {SIMULATION_DISCLAIMER}
        <span style="font-weight:400;opacity:.85"> · Research &amp; education only ·
        Not investment advice · v{__version__}</span></div>""",
        unsafe_allow_html=True,
    )


def fmt_metric(name: str, v: object) -> str:
    if v is None:
        return "n/a"
    try:
        f = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return str(v)
    if f != f:  # NaN
        return "n/a"
    if name in PCT_METRICS:
        return f"{f:.2%}"
    if name.startswith("n_"):
        return f"{int(f):,}"
    return f"{f:,.2f}" if abs(f) >= 100 else f"{f:.3f}"


def format_metrics_frame(df):  # noqa: ANN001, ANN201
    out = df.copy().astype(object)
    for idx in out.index:
        out.loc[idx] = [fmt_metric(str(idx), v) for v in df.loc[idx]]
    return out
