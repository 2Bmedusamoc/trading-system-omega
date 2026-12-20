# Changelog

## 0.2.0 — 2026-12-20
- **Multi-asset engine**: `run_portfolio_backtest` (one strategy per instrument, 1/N or custom
  allocations, per-position concentration cap, portfolio gross-exposure scaling, sells before
  buys, per-instrument calendars with carry-forward valuation). `run_backtest` is now a
  single-instrument wrapper; golden regression values unchanged (behaviour preserved).
- **Statistical significance**: Probabilistic Sharpe Ratio and Deflated Sharpe Ratio
  (Bailey & López de Prado); the registry now records `psr_0`, `dsr` and the number of trials
  on the same dataset fingerprint.
- **Purged K-fold with embargo** for overlapping labels.
- **Independent verification**: core metrics match empyrical-reloaded to 1e-9 (4 seeds).
- CLI: `sample-universe`, `portfolio-backtest`, `backtest --offline-report`.
- GitHub Actions CI: Ubuntu + Windows × Python 3.12/3.13, locked deps, ruff + pytest.
- `docs/LIMITATIONS.md` (project + development-environment limits).
- 139 tests.

## 0.1.0 — 2026-12-20 (first vertical slice)
- Project scaffolding with uv (Python 3.13), pyproject, uv.lock, ruff, pytest.
- Data layer: CSV loader with alias detection and logged transformations; seeded synthetic
  regime-switching generator; Parquet store with JSON provenance, SHA-256 fingerprints,
  tamper detection; DuckDB SQL view.
- Validation: 17 checks (errors vs warnings), never mutates data.
- Indicators (21) and feature registry (23) — all causal; evaluation-only forward labels.
- Strategy interface + registry; STRAT-001 momentum/trend; STRAT-002 z-score mean reversion;
  benchmarks cash / buy-and-hold / simple 12-month momentum.
- Daily backtester (signal at close, fill at next open), hypothetical costs, liquidity cap,
  whole shares, round-trip extraction, provenance.
- Independent risk engine with circuit breakers and diagnostics.
- Metrics with small-sample guards; experiment registry (append-only); walk-forward,
  sensitivity, block-bootstrap; HTML reports; CLI `omega`; Streamlit dashboard.
- 125 tests (unit, integration, regression, dashboard smoke).
- Bug found by tests during development: pandas 3 stores datetimes in µs by default, so
  `DatetimeIndex.asi8` arithmetic assumed ns and missed calendar gaps → fixed with
  `as_unit("ns")`.
- Golden regression values created (`tests/regression/golden_metrics.json`).
