# TRADING SYSTEM Ω

> **SIMULATION ONLY — NO REAL FINANCIAL TRANSACTIONS.**
> Education and quantitative research platform. It contains no broker connector and cannot send
> orders anywhere. Every result is a simulation on historical or synthetic data and is not
> investment advice.

Modular Python platform to import and validate market data, build causal features, run
strategies through a common target-weight interface, simulate them day by day (signal at the
close, fill at the next open with hypothetical costs), apply an independent risk engine, compute
standardised metrics against benchmarks, and keep an append-only experiment registry. A local
Streamlit dashboard exposes all of it.

## Install (Windows PowerShell)

```powershell
# 1. Install uv once (official installer, https://docs.astral.sh/uv/)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# 2. From the project folder
cd TRADING_SYSTEM_OMEGA
uv python install 3.13          # project-local Python, global install untouched
uv sync --all-extras            # creates .venv from pyproject.toml + uv.lock
uv run pytest                   # 158 tests
```

Without uv: `py -3.13 -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -e ".[ui]" pytest ruff`.

macOS / Linux: same `uv` commands (installer: `curl -LsSf https://astral.sh/uv/install.sh | sh`).

## Run

```powershell
uv run omega sample-data                                   # seeded synthetic dataset
uv run omega import-csv data\samples\sample_prices.csv --dataset-id SAMPLE --instrument XYZ
uv run omega backtest --config experiments\configurations\strat001_momentum_baseline.toml
uv run omega backtest --config experiments\configurations\strat002_mean_reversion_baseline.toml
uv run omega sample-universe                               # 3 synthetic instruments
uv run omega portfolio-backtest --dataset-ids SYNTH_U0,SYNTH_U1,SYNTH_U2 --max-position-weight 0.4
uv run omega experiments                                   # registry
uv run streamlit run app.py                                # dashboard → http://localhost:8501
```

Each backtest writes an HTML report to `reports\<EXPERIMENT-ID>.html` and a record in
`experiments\results\`. (Reports load Plotly from its CDN; charts need internet the first time.)

CSV format: one header row with date/open/high/low/close/volume columns (common aliases such as
`Date`, `Close` are detected; extra columns like `Adj Close` are ignored but kept in the raw copy).

## Real data & local training (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\run_study.ps1
```
Downloads real daily history on your machine (Yahoo Finance, personal/research use), trains
strategies with walk-forward validation and writes `exports\STUDY-….zip` (derived results only)
to send back for analysis. Guide: `docs/LOCAL_TRAINING.md`.

## One-click launcher (Windows)

Download `OmegaLauncher.exe` from the latest
[GitHub Release](https://github.com/2Bmedusamoc/trading-system-omega/releases/latest), put it
next to (or inside) the `trading-system-omega` folder and double-click it. It offers a menu:
study, dashboard, update, hold-out, tests, exports, Pine export. It is unsigned, so Windows
SmartScreen will warn ("More info" → "Run anyway"); it is built by GitHub Actions from
`launcher/omega_launcher.py`, which you can read.

## TradingView (analysis and alerts only)

```powershell
uv run omega export-pine --all          # writes pine\omega_<strategy>.pine
```
Open TradingView → Pine Editor, paste a file, "Add to chart", then look at the Strategy Tester.
Fills happen at the next bar's open like the Omega engine, but TradingView sizes positions in
% of equity and applies costs as a single percentage, so numbers will differ slightly.
The scripts emit `alert()` messages for visual alerts. **Never connect these alerts to a
broker (webhooks)**: that would be real automated trading, outside this project's scope.

## What is implemented (v0.4.0)

| Area | Status |
|---|---|
| Data: CSV import, synthetic generator, Parquet store, provenance metadata, DuckDB SQL view | TESTED |
| Data validation (missing, duplicates, order, OHLC, volume, gaps, frequency, stale, extreme moves, adjustment) | TESTED |
| 21 indicators, 23 named causal features, evaluation-only forward labels | TESTED |
| Strategy interface + registry; STRAT-001 Momentum/Trend; STRAT-002 Mean Reversion; 3 benchmarks | TESTED |
| Daily simulator: close→next open, commission/spread/slippage, liquidity cap, whole shares | TESTED |
| Independent risk engine: limits, cash, duplicate orders, drawdown halt, emergency stop, data gate | TESTED |
| Metrics with small-sample guards; benchmark comparison | TESTED |
| Experiment registry, walk-forward folds, sensitivity, block-bootstrap Sharpe CI | TESTED |
| HTML report, Streamlit dashboard (7 pages) | TESTED (headless) |
| Multi-asset portfolio engine (allocations, concentration & gross limits) | TESTED |
| Probabilistic & Deflated Sharpe, purged K-fold | TESTED |
| Core metrics vs empyrical-reloaded | VERIFIED |
| Real-data providers, walk-forward training, study export/ingest, hold-out guard | TESTED (offline) |
| Windows launcher (.exe built by CI) | IMPLEMENTED (CI build; not yet run by a human) |
| TradingView Pine v6 export | TESTED (text); not yet compiled in TradingView |
| ML, regime detection, stat-arb | PLANNED |

Known limits: see `docs/LIMITATIONS.md`.

See `docs/` for architecture, decisions, sources, licences, validation protocol and roadmap.
