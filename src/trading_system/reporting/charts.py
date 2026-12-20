"""Plotly figures shared by the HTML report and the Streamlit dashboard.

Colour = identity, assigned in a fixed order per run (strategy first, then
benchmarks), never by rank. One y-axis per chart (no dual axes).
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from trading_system.analytics.metrics import drawdown_series

SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#6a4ce2", "#ee7fac", "#008a17"]
NEUTRAL = "#8a8a8a"
TEXT = "#191919"
GRID = "#e6e6e6"


def _color_map(names: list[str]) -> dict[str, str]:
    out, i = {}, 0
    for n in names:
        if n == "cash":
            out[n] = NEUTRAL
        else:
            out[n] = SERIES_COLORS[i % len(SERIES_COLORS)]
            i += 1
    return out


def _layout(fig: go.Figure, title: str, ytitle: str, yfmt: str | None = None) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0, "font": {"size": 15, "color": TEXT}},
        template="plotly_white",
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        margin={"l": 60, "r": 20, "t": 60, "b": 40},
        height=380,
        font={"color": TEXT},
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID)
    fig.update_yaxes(title=ytitle, gridcolor=GRID, zerolinecolor=GRID, tickformat=yfmt)
    return fig


def equity_figure(curves: dict[str, pd.Series], *, normalise: bool = True) -> go.Figure:
    """Equity curves (optionally indexed to 1.0 at the first bar)."""
    cmap = _color_map(list(curves))
    fig = go.Figure()
    for name, s in curves.items():
        y = s / s.iloc[0] if normalise and len(s) else s
        fig.add_trace(
            go.Scatter(
                x=s.index,
                y=y,
                name=name,
                mode="lines",
                line={
                    "width": 2.5 if name == next(iter(curves)) else 1.5,
                    "color": cmap[name],
                    "dash": "dot" if name == "cash" else "solid",
                },
                hovertemplate="%{y:.3f}" if normalise else "%{y:,.0f}",
            )
        )
    return _layout(
        fig,
        "Simulated equity (net of hypothetical costs)",
        "Growth of 1" if normalise else "Virtual equity",
    )


def drawdown_figure(curves: dict[str, pd.Series]) -> go.Figure:
    cmap = _color_map(list(curves))
    fig = go.Figure()
    for name, s in curves.items():
        if name == "cash":
            continue
        dd = drawdown_series(s)
        fig.add_trace(
            go.Scatter(
                x=dd.index,
                y=dd,
                name=name,
                mode="lines",
                line={"width": 1.5, "color": cmap[name]},
                fill="tozeroy" if name == next(iter(curves)) else None,
                hovertemplate="%{y:.1%}",
            )
        )
    return _layout(fig, "Drawdown from running peak", "Drawdown", ".0%")


def price_figure(
    data: pd.DataFrame,
    fills: pd.DataFrame | None = None,
    overlays: dict[str, pd.Series] | None = None,
) -> go.Figure:
    """Close price with optional indicator overlays and simulated fill markers."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=data.index,
            y=data["close"],
            name="close",
            mode="lines",
            line={"width": 1.5, "color": "#4a4a4a"},
        )
    )
    for i, (name, s) in enumerate((overlays or {}).items()):
        fig.add_trace(
            go.Scatter(
                x=s.index,
                y=s,
                name=name,
                mode="lines",
                line={"width": 1.5, "color": SERIES_COLORS[i % 6]},
            )
        )
    if fills is not None and not fills.empty:
        for side, sym, col in (
            ("buy", "triangle-up", "#008a17"),
            ("sell", "triangle-down", "#ec4647"),
        ):
            f = fills[fills["side"] == side]
            if len(f):
                fig.add_trace(
                    go.Scatter(
                        x=f["timestamp"],
                        y=f["fill_price"],
                        name=f"simulated {side}",
                        mode="markers",
                        marker={
                            "symbol": sym,
                            "size": 10,
                            "color": col,
                            "line": {"width": 1.5, "color": "white"},
                        },
                        hovertemplate=f"{side} @ %{{y:.2f}}<extra></extra>",
                    )
                )
    return _layout(fig, "Price and simulated fills", "Price")
