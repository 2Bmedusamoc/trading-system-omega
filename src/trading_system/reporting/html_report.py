"""Self-contained HTML backtest report (opens in any browser)."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

from trading_system import SIMULATION_DISCLAIMER
from trading_system.analytics.metrics import compute_metrics, metrics_table
from trading_system.backtesting.engine import BacktestResult
from trading_system.reporting.charts import drawdown_figure, equity_figure

PCT = {
    "total_return",
    "cagr",
    "annual_volatility",
    "max_drawdown",
    "win_rate",
    "time_in_market",
    "avg_exposure",
    "costs_pct_initial",
}


def _fmt(metric: str, v: object) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "n/a"
    if metric in PCT:
        return f"{float(v):.2%}"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:,.2f}" if abs(v) >= 100 else f"{v:.3f}"
    return html.escape(str(v))


def _table(df: pd.DataFrame) -> str:
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    rows = "".join(
        "<tr><td>"
        + html.escape(str(i))
        + "</td>"
        + "".join(f"<td>{_fmt(str(i), v)}</td>" for v in r)
        + "</tr>"
        for i, r in zip(df.index, df.to_numpy(), strict=True)
    )
    return f"<table><thead><tr><th></th>{head}</tr></thead><tbody>{rows}</tbody></table>"


def _kv(d: dict) -> str:
    return (
        "<table>"
        + "".join(
            f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
            for k, v in d.items()
        )
        + "</table>"
    )


def write_html_report(
    results: dict[str, BacktestResult],
    path: str | Path,
    *,
    title: str | None = None,
    experiment_id: str | None = None,
    include_plotlyjs: str | bool = "cdn",
) -> Path:
    key = next(iter(results))
    main = results[key]
    reports = {
        k: compute_metrics(
            r.equity_curve, round_trips=r.round_trips, fills=r.fills, weights=r.equity["weight"]
        )
        for k, r in results.items()
    }
    mt = metrics_table(reports)
    curves = {k: r.equity_curve for k, r in results.items()}
    eq_html = equity_figure(curves).to_html(full_html=False, include_plotlyjs=include_plotlyjs)
    dd_html = drawdown_figure(curves).to_html(full_html=False, include_plotlyjs=False)
    notes = reports[key].notes
    title = title or f"Backtest report — {main.strategy.get('name', key)}"
    halt = (
        f"<div class='halt'>SIMULATION HALTED: {html.escape(str(main.halt_diagnostic))}</div>"
        if main.halted
        else ""
    )
    risk_counts = (
        main.risk_events.groupby(["kind", "rule"]).size().rename("count").reset_index()
        if not main.risk_events.empty
        else pd.DataFrame(columns=["kind", "rule", "count"])
    )
    risk_html = (
        "<table><tr><th>kind</th><th>rule</th><th>count</th></tr>"
        + "".join(
            f"<tr><td>{r.kind}</td><td>{r.rule}</td><td>{r.count}</td></tr>"
            for r in risk_counts.itertuples()
        )
        + "</table>"
    )
    body = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:1100px;margin:0 auto;
padding:0 20px 40px;color:#191919}}
.banner{{position:sticky;top:0;background:#7a1f1f;color:#fff;padding:8px 14px;font-weight:700;
letter-spacing:.04em;z-index:10}}
.halt{{background:#fdecea;border-left:4px solid #ec4647;padding:10px;margin:12px 0}}
table{{border-collapse:collapse;margin:8px 0 20px;font-size:13px}}
td,th{{border-bottom:1px solid #e6e6e6;padding:4px 10px;text-align:right}}
td:first-child,th:first-child{{text-align:left}}
h2{{margin-top:28px;border-bottom:1px solid #e6e6e6;padding-bottom:4px}}
.muted{{color:#666;font-size:13px}}
</style></head><body>
<div class="banner">{SIMULATION_DISCLAIMER}</div>
<h1>{html.escape(title)}</h1>
<p class="muted">Experiment: {html.escape(experiment_id or "not recorded")} ·
Dataset: {html.escape(str(main.provenance.get("dataset_id")))} ·
Period: {main.provenance["sim_start"]} → {main.provenance["sim_end"]} ·
Status: {main.strategy.get("status")} research model. Results are historical simulations and are
NOT investment advice nor evidence of future performance.</p>
{halt}
<h2>Hypothesis</h2><p>{html.escape(main.strategy.get("hypothesis", ""))}</p>
<h2>Equity and drawdown</h2>{eq_html}{dd_html}
<h2>Metrics (strategy vs benchmarks, same dates &amp; cost assumptions)</h2>{_table(mt)}
<p class="muted">Notes: {html.escape("; ".join(f"{k}: {v}" for k, v in notes.items()) or "none")}</p>
<h2>Parameters</h2>{_kv(main.strategy.get("params", {}))}
<h2>Hypothetical cost &amp; execution assumptions</h2>
{_kv(main.provenance["cost_assumptions"])}{_kv(main.provenance["execution_assumptions"])}
<p class="muted">{html.escape(main.provenance["cost_note"])}</p>
<h2>Risk engine events</h2>{risk_html}
<h2>Known limitations</h2><ul>{"".join(f"<li>{html.escape(x)}</li>" for x in main.strategy.get("limitations", []))}</ul>
<h2>Provenance</h2>{_kv({k: v for k, v in main.provenance.items() if k not in ("cost_assumptions", "execution_assumptions")})}
</body></html>"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path
